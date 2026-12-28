/* Experimental controller v1.10 radio bridge. Read-only embedded profile; live
 * configuration/persistent on-pad registration are NOT yet integrated.
 * RF packet construction follows the upstream MIT combined packet implementation.
 * Never installs/operates on the user's physical device in build/tests. */
#include "raw_bridge.h"
#include "../shared/keyboard_rf.h"
#include <stddef.h>
extern const Profile new_profile;
typedef struct {
 uint32_t stamp,last_ack,last_send,physical,last_tick,ms;
 uint8_t cap,delivered,active,sequence,inflight;
 Engine engine;
 Keyboard current,queued[4];
 uint8_t seq[4];
 Output output;
} TxState;
#define TX ((volatile TxState *)0x00847e40u)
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
typedef char state_fits[(sizeof(TxState)<=448)?1:-1];
extern void *stock_rf_ring_head(void);
extern int stock_rf_tx(uint32_t,const void*,uint32_t,uint32_t);
extern void stock_rf_stick_send(const uint8_t*,uint32_t);
extern void stock_rf_stick_build(uint8_t*,const uint8_t*,uint32_t);
extern void stock_rf_start(const uint8_t*,uint32_t,uint32_t);
extern void stock_rf_set_link(uint32_t);
void *memset(void *d,int c,size_t n){uint8_t *p=d;while(n--)*p++=(uint8_t)c;return d;}
static TxState *state(void){
 TxState *s=(TxState *)TX;
 if(s->stamp!=0x39424954u){memset(s,0,sizeof(*s));s->stamp=0x39424954u;}
 return s;
}
static int capable(TxState *s){return s->cap && (uint32_t)(TICK-s->last_ack)<CAP_TICKS;}
/* Physical scan at 0x5622; preserves raw stock word, so existing power and Map
 * logic sees unchanged inputs. Only custom report compositor uses this snapshot.
 * Experimental static profiles are activated after neutral to avoid jumping
 * between stock and custom mappings in the middle of an existing held chord. */
uint32_t custom_scan(uint32_t raw){
 TxState *s=state();
 uint32_t physical=logical_input(raw,M16(0x00846d40u));
 s->physical=physical;
 if(!capable(s)){s->active=0;return raw;}
 if(!s->active){
   if(physical)return raw;
   engine_reset(&s->engine);s->last_tick=TICK;s->ms=0;s->active=1;
 }
 /* Clock is a 32-bit 16MHz counter, convert to monotonic milliseconds below
    using incremental elapsed ticks to tolerate wrap. */
 uint32_t elapsed=(uint32_t)(TICK-s->last_tick)/16000u;
 s->last_tick+=elapsed*16000u;s->ms+=elapsed;
 engine_tick(&s->engine,&new_profile,physical,s->ms,s->delivered!=0,&s->output);
 s->delivered=0;
 s->current.modifiers=s->output.modifiers;s->current.reserved=0;
 for(unsigned i=0;i<6;i++)s->current.keys[i]=s->output.keys[i];
 return raw;
}
/* Stock report data: 32-bit button mask, two 32-bit stick words, LT/RT bytes.
 * Keep original analog values on identity bindings; a deliberate digital
 * remapping to trigger outputs uses full scale. */
uint32_t custom_report(uint8_t *data){
 TxState *s=state();
 if(!s->active||!capable(s))return 0;
 uint32_t *buttons=(uint32_t *)data;
 *buttons=raw_output(*buttons,s->output.pad);
 for(unsigned i=0;i<2;i++){
  uint8_t k=(uint8_t)(LT+i);const Binding *b=&new_profile.map[s->engine.layer_for[k]][k];
  if(b->kind==INHERIT)b=&new_profile.map[0][k];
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
  s->queued[cur]=s->current;s->seq[cur]=++s->sequence;s->last_send=TICK;
 }
 return ok;
}
void *custom_ring_head(void){state()->inflight=0;return stock_rf_ring_head();}
void custom_rf_send(const uint8_t *data,uint32_t len){
 TxState *s=state();
 if(!s->active||!capable(s)||len!=16u){s->inflight=0;stock_rf_stick_send(data,len);return;}
 uint8_t packet[32];stock_rf_stick_build(packet,data,len);
 unsigned i=RING_TAIL&3u;
 kb_pack(packet,&s->queued[i],s->seq[i]);s->inflight=1;
 M32(0x00846fd8u)=KB_LEN+1u;M8(0x00846fdcu)=KB_LEN;
 RF_CHAN_TX[M8(0x00846178u)]++;M32(0x00846168u)++;
 if(M8(0x00846179u)==1u)M8(0x00846179u)=2u;
 stock_rf_start(packet,KB_LEN,590u);
}
void custom_rf_ack(uint32_t up){
 TxState *s=state();
 s->cap=RF_RX[5+KB_ACK_OFF]==KB_CAP;s->last_ack=TICK;
 if(s->inflight&&s->cap)s->delivered=1;
 s->inflight=0;
 stock_rf_set_link(up);
}
