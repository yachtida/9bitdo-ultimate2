#include "store.h"
#include <string.h>
typedef char binding_size_check[(sizeof(Binding)==20)?1:-1];
static uint32_t le32(const uint8_t *p){return p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24;}
static void put32(uint8_t*p,uint32_t v){for(unsigned i=0;i<4;i++)p[i]=(uint8_t)(v>>(8*i));}
static uint32_t crc_update(uint32_t crc,const uint8_t*b,unsigned n){while(n--){crc^=*b++;for(unsigned j=0;j<8;j++)crc=(crc>>1)^((crc&1)?0xedb88320u:0);}return crc;}
static bool erased(const uint8_t*p,unsigned n){while(n--)if(*p++!=0xff)return false;return true;}
static bool same(const uint8_t*a,const uint8_t*b,unsigned n){while(n--)if(*a++!=*b++)return false;return true;}
static bool decode_record(uint8_t *r,uint8_t *target,Binding *b){
 if(le32(r)!=0x314a4239u||r[4]<PL||r[4]>=U2W_BUTTONS||r[5]||r[6]||r[7]||le32(r+28)!=~crc_update(~0u,r,28))return false;
 *target=r[4];memcpy(b,r+8,20);return binding_valid(b,0,*target)&&(b->kind==PAD_CHORD||b->kind==SEQUENCE);
}
bool store_open(Store*s,StoreRead read,void*ctx){
 uint8_t header[12],raw[32];memset(s,0,sizeof(*s));
 if(!read(ctx,0,header,12)||le32(header)!=0x4c573255u||(header[4]!=1&&header[4]!=2)||header[5]||((unsigned)header[6]|(unsigned)header[7]<<8)!=STORE_BODY_SIZE)return false;
 uint32_t crc=~0u;
 for(unsigned l=0;l<U2W_LAYERS;l++)for(unsigned b=0;b<U2W_BUTTONS;b++){
  Binding x;
  if(!read(ctx,12+20*(l*U2W_BUTTONS+b),&x,20)||!binding_valid(&x,l,b)||(header[4]==1&&x.kind==SEQUENCE))return false;
  crc=crc_update(crc,(uint8_t*)&x,20);
 }
 if(~crc!=le32(header+8))return false;
 s->next=STORE_FLASH_SIZE;
 for(unsigned off=STORE_JOURNAL;off+32<=STORE_FLASH_SIZE;off+=32){
  if(!read(ctx,off,raw,32))return false;
  if(erased(raw,32)){if(s->next==STORE_FLASH_SIZE)s->next=(uint16_t)off;continue;}
  /* Never reuse a torn or partially programmed record. */
  s->next=(uint16_t)(off+32);
  Binding b;uint8_t t;
  if(decode_record(raw,&t,&b)){s->extra[t-PL]=b;s->mask|=(uint8_t)(1u<<(t-PL));}
 }
 s->valid=1;return true;
}
bool store_lookup(const Store*s,StoreRead read,void*ctx,uint8_t l,uint8_t b,Binding*out){
 if(!s->valid||l>=U2W_LAYERS||b>=U2W_BUTTONS)return false;
 if(l==0&&b>=PL&&(s->mask&(1u<<(b-PL)))){*out=s->extra[b-PL];return true;}
 return read(ctx,12+20*(l*U2W_BUTTONS+b),out,20)&&binding_valid(out,l,b);
}
bool store_append(Store*s,StoreRead read,StoreWrite write,void*ctx,uint8_t target,const Binding*b){
 if(!s->valid||target<PL||target>=U2W_BUTTONS||(b->kind!=PAD_CHORD&&b->kind!=SEQUENCE)||!binding_valid(b,0,target)||s->next+32u>STORE_FLASH_SIZE)return false;
 uint8_t r[32],verify[32];
 if(!read(ctx,s->next,verify,32)||!erased(verify,32))return false;
 memset(r,0,sizeof(r));put32(r,0x314a4239u);r[4]=target;memcpy(r+8,b,20);put32(r+28,~crc_update(~0u,r,28));
 unsigned off=s->next;s->next+=32;
 /* Body+CRC first, magic last. A power loss never turns a partial into a valid record. */
 if(!write(ctx,off+4,r+4,28)||!write(ctx,off,r,4)||!read(ctx,off,verify,32)||!same(r,verify,32))return false;
 s->extra[target-PL]=*b;s->mask|=(uint8_t)(1u<<(target-PL));return true;
}
