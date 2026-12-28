#include "../firmware/controller/store.h"
#include <assert.h>
#include <string.h>
#include <stdio.h>
static uint8_t sector[4096];static int fail;
static bool rd(void*c,uint32_t o,void*d,uint16_t n){(void)c;if(o+n>sizeof sector)return false;memcpy(d,sector+o,n);return true;}
static bool wr(void*c,uint32_t o,const void*d,uint16_t n){(void)c;const uint8_t *b=d;if(o+n>sizeof sector)return false;if(fail&&n==4)return false;for(unsigned i=0;i<n;i++){if((sector[o+i]&b[i])!=b[i])return false;sector[o+i]&=b[i];}return true;}
static void put(uint8_t*p,uint32_t v){for(unsigned i=0;i<4;i++)p[i]=(uint8_t)(v>>(8*i));}
static uint32_t crc32(const uint8_t*p,unsigned n){uint32_t c=~0u;while(n--){c^=*p++;for(unsigned i=0;i<8;i++)c=(c>>1)^((c&1)?0xedb88320u:0);}return ~c;}
int main(void){
 Profile p;profile_init(&p);memset(sector,0xff,sizeof sector);memcpy(sector,"U2WL",4);sector[4]=1;sector[5]=0;sector[6]=STORE_BODY_SIZE&255;sector[7]=STORE_BODY_SIZE>>8;
 memcpy(sector+12,&p,sizeof p);put(sector+8,crc32(sector+12,sizeof p));
 Store s;assert(store_open(&s,rd,0));assert(s.next==1792);
 Binding b={.kind=PAD_CHORD,.length=2,.gap_ms=35,.code={RT,LT}},out;
 assert(store_append(&s,rd,wr,0,PL,&b));assert(store_lookup(&s,rd,0,0,PL,&out)&&out.code[0]==RT);
 assert(store_open(&s,rd,0));assert(store_lookup(&s,rd,0,0,PL,&out)&&out.code[1]==LT);
 fail=1;b.code[0]=LT;b.code[1]=RT;assert(!store_append(&s,rd,wr,0,PL,&b));fail=0;
 assert(store_open(&s,rd,0));assert(store_lookup(&s,rd,0,0,PL,&out)&&out.code[0]==RT);
 assert(s.next==1792+64);assert(store_append(&s,rd,wr,0,PL,&b));
 assert(store_open(&s,rd,0));assert(store_lookup(&s,rd,0,0,PL,&out)&&out.code[0]==LT);
 Binding seq={.kind=SEQUENCE,.length=3,.gap_ms=35,.code={RT,SEQ_PAD_UP+RT,RT}};
 assert(store_append(&s,rd,wr,0,R4,&seq));assert(store_open(&s,rd,0));
 assert(store_lookup(&s,rd,0,0,R4,&out)&&out.kind==SEQUENCE&&out.code[1]==SEQ_PAD_UP+RT);
 /* New v2 profile works, old v1 profile cannot misinterpret new instructions. */
 p.map[0][R4]=seq;memset(sector,0xff,sizeof sector);memcpy(sector,"U2WL",4);sector[4]=2;sector[5]=0;
 sector[6]=STORE_BODY_SIZE&255;sector[7]=STORE_BODY_SIZE>>8;memcpy(sector+12,&p,sizeof p);put(sector+8,crc32(sector+12,sizeof p));
 assert(store_open(&s,rd,0));assert(store_lookup(&s,rd,0,0,R4,&out)&&out.kind==SEQUENCE);
 sector[4]=1;assert(!store_open(&s,rd,0));sector[4]=2;assert(store_open(&s,rd,0));
 sector[100]^=1;assert(!store_open(&s,rd,0));assert(!store_append(&s,rd,wr,0,PL,&b));
 puts("store: CRC, readback, append-only journal, interrupted commit and recovery passed");
}
