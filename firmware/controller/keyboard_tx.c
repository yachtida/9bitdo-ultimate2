/* Experimental controller v1.10 radio bridge. Static fallback profile plus bounded XInput macro-slot storage and ordered chord journal.
 * RF packet construction follows the upstream MIT combined packet implementation.
 * Never installs/operates on the user's physical device in build/tests. */
#include "raw_bridge.h"
#include "store.h"
#include "../shared/keyboard_rf.h"
#include <stddef.h>
extern const Profile new_profile;
typedef struct {
 uint32_t stamp,last_ack,last_send,physical,last_tick,ms;
 uint8_t cap,delivered,active,sequence,inflight,scanned_store,blocked;
 Capture capture;
 Store store;
 Engine engine;
 Keyboard current,queued[4];
 uint8_t seq[4];
 Output output,queued_output[4],inflight_output;
} TxState;
#define TX ((volatile TxState *)0x00847c00u)
#define M8(a) (*(volatile uint8_t *)(a))
#define M16(a) (*(volatile uint16_t *)(a))
#define M32(a) (*(volatile uint32_t *)(a))
#define TICK M32(0x00800740u)
#define RF_RX (*(uint8_t *volatile *)0x0084616cu)
#define RF_CHAN_TX ((volatile uint16_t *)0x0084701au)
#define RING_TAIL M32(0x008461d0u)
#define RING_HEAD M32(0x008461d4u)
#define CAP_TICKS 4000000u
#define HEARTBEAT 640000u
typedef char state_fits[(sizeof(TxState)<=1024)?1:-1];
extern void stock_24g_init(void);
extern void *stock_rf_ring_head(void);
extern int stock_rf_tx(uint32_t,const void*,uint32_t,uint32_t);
extern void stock_rf_stick_send(const uint8_t*,uint32_t);
extern void stock_rf_stick_build(uint8_t*,const uint8_t*,uint32_t);
extern void stock_rf_start(const uint8_t*,uint32_t,uint32_t);
extern void stock_rf_set_link(uint32_t);
void *memset(void *d,int c,size_t n){uint8_t *p=d;while(n--)*p++=(uint8_t)c;return d;}
void *memcpy(void *d,const void*s,size_t n){uint8_t*p=d;const uint8_t*q=s;while(n--)*p++=*q++;return d;}
extern void stock_flash_write(uint32_t addr,const void *data,uint32_t len);
static int reserved_unused(void){
 /* Stock config record 0x8466cc; profile 3 macro-section flag/count. */
 const volatile uint8_t *p=(const volatile uint8_t *)(0x008466ccu+932u);
 return !(p[0]==0x11&&p[1]==0x09&&p[2]==0x20&&p[3]==0x20&&p[4]>=4u);
}
static bool flash_read_local(void*ctx,uint32_t off,void*dst,uint16_t n){
 (void)ctx;
 if(off>STORE_FLASH_SIZE||n>STORE_FLASH_SIZE-off)return false;
 typedef void(*ReadFn)(uint32_t,uint32_t,void*);
 ReadFn f=*(ReadFn volatile *)0x00844904u;
 if(!f)return false;
 f(STORE_FLASH_BASE+off,n,dst);return true;
}
static bool flash_write_local(void*ctx,uint32_t off,const void*src,uint16_t n){
 (void)ctx;
 /* Only append journal records. Never erase or write stock profile header here. */
 if(!reserved_unused()||off<STORE_JOURNAL||off>STORE_FLASH_SIZE||n>STORE_FLASH_SIZE-off)return false;
 stock_flash_write(STORE_FLASH_BASE+off,src,n);return true;
}
static void profile_lookup(void*ctx,uint8_t layer,uint8_t button,Binding*out){
 TxState*s=ctx;
 if(layer==0&&button>=PL&&reserved_unused()&&(s->store.mask&(1u<<(button-PL)))){*out=s->store.extra[button-PL];return;}
 if(s->store.valid&&reserved_unused()&&store_lookup(&s->store,flash_read_local,0,layer,button,out))return;
 *out=new_profile.map[layer][button];
}

static TxState *state(void){
 TxState *s=(TxState *)TX;
 if(s->stamp!=0x39424954u){memset(s,0,sizeof(*s));s->stamp=0x39424954u;}
 return s;
}
void custom_24g_init(void){memset((void*)TX,0,sizeof(TxState));stock_24g_init();}
static int analog_neutral(void){uint16_t v=M16(0x00846d40u);return (v&255u)<=8u&&(v>>8)<=8u;}
static int capable(TxState *s){return s->cap && (uint32_t)(TICK-s->last_ack)<CAP_TICKS;}
/* Physical scan at 0x5622; preserves raw stock word, so existing power and Map
 * logic sees unchanged inputs. Only custom report compositor uses this snapshot.
 * Experimental static profiles are activated after neutral to avoid jumping
 * between stock and custom mappings in the middle of an existing held chord. */
uint32_t custom_scan(uint32_t raw){
 TxState *s=state();
 uint32_t physical=logical_input(raw,M16(0x00846d40u));
 s->physical=physical;
 if(!capable(s)){
   if(s->active&&(physical||!analog_neutral()))s->blocked=1;
   s->active=0;capture_reset(&s->capture);
   if(!physical&&analog_neutral())s->blocked=0;
   return raw;
 }
 if(!s->active){
   if(physical||!analog_neutral())return raw;
   s->blocked=0;
   if(!s->scanned_store){if(reserved_unused())store_open(&s->store,flash_read_local,0);s->scanned_store=1;}
   engine_reset(&s->engine);capture_reset(&s->capture);s->last_tick=TICK;s->ms=0;s->active=1;
 }
 /* Clock is a 32-bit 16MHz counter, convert to monotonic milliseconds below
    using incremental elapsed ticks to tolerate wrap. */
 uint32_t elapsed=(uint32_t)(TICK-s->last_tick)/16000u;
 s->last_tick+=elapsed*16000u;s->ms+=elapsed;
 uint32_t previous=s->capture.previous;
 capture_update(&s->capture,physical);
 uint32_t extras=physical&(LOGICAL_BIT(PL)|LOGICAL_BIT(PR)|LOGICAL_BIT(L4)|LOGICAL_BIT(R4));
 if((physical&LOGICAL_BIT(STAR))&&!(previous&LOGICAL_BIT(STAR))&&extras&&!(extras&(extras-1))){
   uint8_t target=PL;while(!(extras&LOGICAL_BIT(target)))target++;
   Binding b;
   if(capture_binding(&s->capture,target,35,&b)){
     if(s->store.valid){
       (void)store_append(&s->store,flash_read_local,flash_write_local,0,target,&b);
     }else{
       /* Embedded developer profile: volatile override only until host provisions a slot. */
       s->store.extra[target-PL]=b;s->store.mask|=(uint8_t)(1u<<(target-PL));
     }
   }
   s->blocked=1;engine_reset(&s->engine);
 }
 if(s->blocked){
   memset(&s->output,0,sizeof s->output);
   if(!physical){s->blocked=0;capture_reset(&s->capture);}
 }else engine_tick_lookup(&s->engine,profile_lookup,s,physical,s->ms,s->delivered!=0,&s->output);
 s->delivered=0;
 s->current.modifiers=s->output.modifiers;s->current.reserved=0;
 for(unsigned i=0;i<6;i++)s->current.keys[i]=s->output.keys[i];
 return (s->blocked||(physical&LOGICAL_BIT(STAR)&&extras))?(raw&~(1u<<27)):raw;
}
/* Stock report data: 32-bit button mask, two 32-bit stick words, LT/RT bytes.
 * Keep original analog values on identity bindings; a deliberate digital
 * remapping to trigger outputs uses full scale. */
uint32_t custom_report(uint8_t *data){
 TxState *s=state();
 if(!s->active||!capable(s)){
   if(s->blocked){uint32_t *v=(uint32_t *)data;*v=raw_output(*v,0);data[12]=data[13]=0;}
   return 0;
 }
 uint32_t *buttons=(uint32_t *)data;
 *buttons=raw_output(*buttons,s->output.pad);
 for(unsigned i=0;i<2;i++){
  uint8_t k=(uint8_t)(LT+i);const Binding *b=&s->engine.selected[k];
  if(!(s->engine.active&LOGICAL_BIT(k))){
    /* Preserve partial analog travel on ordinary unmapped triggers. */
    if(!(s->output.pad&LOGICAL_BIT(k))&&!(s->physical&LOGICAL_BIT(k))&&!s->blocked&&(s->engine.analog_identity&(1u<<i)))continue;
    data[12+i]=(s->output.pad&LOGICAL_BIT(k))?255u:0u;continue;
  }
  int identity=b->kind==PAD_CHORD&&b->length==1&&b->code[0]==k;
  if(identity && (s->physical&LOGICAL_BIT(k)) && (s->output.pad&LOGICAL_BIT(k)))continue;
  if(identity && !(s->physical&LOGICAL_BIT(k)) && !(s->output.pad&LOGICAL_BIT(k)))continue;
  data[12+i]=(s->output.pad&LOGICAL_BIT(k))?255u:0u;
 }
 /* Force a report for keyboard-only changes and refresh watchdog. */
 unsigned cur=RING_HEAD&3u, prev=(cur+3u)&3u;
 const uint8_t *a=(const uint8_t *)&s->current,*b=(const uint8_t *)&s->queued[prev];
 for(unsigned i=0;i<8;i++)if(a[i]!=b[i])return 1;
 return (uint32_t)(TICK-s->last_send)>=HEARTBEAT;
}
int custom_queue(uint32_t t,const void *data,uint32_t n,uint32_t arg){
 TxState *s=state();unsigned cur=RING_HEAD&3u;
 int ok=stock_rf_tx(t,data,n,arg);
 if(ok&&t==5&&n==16&&s->active&&capable(s)){
  s->queued[cur]=s->current;s->queued_output[cur]=s->output;s->seq[cur]=++s->sequence;s->last_send=TICK;
 }
 return ok;
}
void *custom_ring_head(void){state()->inflight=0;return stock_rf_ring_head();}
void custom_rf_send(const uint8_t *data,uint32_t len){
 TxState *s=state();
 if(!s->active||!capable(s)||len!=16u){s->inflight=0;stock_rf_stick_send(data,len);return;}
 uint8_t packet[32];stock_rf_stick_build(packet,data,len);
 unsigned i=RING_TAIL&3u;
 kb_pack(packet,&s->queued[i],s->seq[i]);s->inflight_output=s->queued_output[i];s->inflight=1;
 M32(0x00846fd8u)=KB_LEN+1u;M8(0x00846fdcu)=KB_LEN;
 RF_CHAN_TX[M8(0x00846178u)]++;M32(0x00846168u)++;
 if(M8(0x00846179u)==1u)M8(0x00846179u)=2u;
 stock_rf_start(packet,KB_LEN,590u);
}
void custom_rf_ack(uint32_t up){
 TxState *s=state();
 s->cap=RF_RX[5+KB_ACK_OFF]==KB_CAP;s->last_ack=TICK;
 if(s->inflight&&s->cap&&s->inflight_output.pad==s->output.pad&&s->inflight_output.modifiers==s->output.modifiers){
   unsigned i=0;while(i<6&&s->inflight_output.keys[i]==s->output.keys[i])i++;
   if(i==6)s->delivered=1;
 }
 s->inflight=0;
 stock_rf_set_link(up);
}
/* Private read-only probe/reload on existing vendor channel (USB or 2.4G).
 * Actual profile writes reuse the stock macro data commands, guarded by app
 * on device capability, macro-unused state, and readback. */
extern void stock_config_dispatch(const uint8_t*,uint8_t);
extern int stock_config_usb_send(const uint8_t*,uint32_t,uint32_t);
extern void stock_config_rf_send(uint32_t,const uint8_t*);
void custom_config_dispatch(const uint8_t *req,uint8_t via_rf){
 uint16_t cmd=req[0]|(uint16_t)req[1]<<8;
 if(cmd!=0x9b00u){stock_config_dispatch(req,via_rf);return;}
 TxState*s=state();
 uint16_t sub=req[2]|(uint16_t)req[3]<<8;
 uint8_t status=0;
 if(sub==1){
   if(s->physical||!reserved_unused())status=1;
   else{memset(&s->store,0,sizeof s->store);s->scanned_store=0;s->active=0;engine_reset(&s->engine);}
 }else if(sub!=0)status=2;
 else if(s->physical)status=1;
 uint8_t reply[63];memset(reply,0,sizeof reply);
 reply[0]=4;memcpy(reply+1,req,16);reply[1]=4;reply[2]=0;reply[3]=0;reply[4]=0x9b;
 reply[5]=12;reply[6]=0;
 reply[17]='9';reply[18]='B';reply[19]='2';reply[20]='W';
 reply[21]=2;reply[22]=(uint8_t)reserved_unused();reply[23]=s->store.valid;
 reply[24]=status;reply[25]=(uint8_t)s->store.next;reply[26]=(uint8_t)(s->store.next>>8);reply[27]=s->store.mask;reply[28]=s->cap;
 if(via_rf)stock_config_rf_send(29,reply);else (void)stock_config_usb_send(reply,63,2);
}
