#include "remap.h"
#include <string.h>
#define BIT(i) (UINT32_C(1) << (i))
#define MASK ((UINT32_C(1)<<U2W_BUTTONS)-1)
static bool pad_code(uint8_t n) { return n <= RIGHT && n != STAR && n != HOME; } /* Star is reserved for on-pad registration. */
static bool identity(const Binding *b,uint8_t k){return b->kind==PAD_CHORD&&b->length==1&&b->code[0]==k;}
static bool key_code(uint8_t k){return k>=4&&k<=0xA4;}
static uint8_t step_size(uint8_t op){return op>=SEQ_KEY_DOWN?2:1;}
/* One binding owns its own output; releasing a key here does not release
 * another independently held binding. No more than six held keys per sequence. */
static bool sequence_step(Output *o,const uint8_t *c){
 uint8_t op=c[0],v;
 if(op<32){if(!pad_code(op)||(o->pad&BIT(op)))return false;o->pad|=BIT(op);return true;}
 if(op<64){v=op-SEQ_PAD_UP;if(!pad_code(v)||!(o->pad&BIT(v)))return false;o->pad&=~BIT(v);return true;}
 v=c[1];
 if(op==SEQ_MOD_DOWN){if(!v||(o->modifiers&v))return false;o->modifiers|=v;return true;}
 if(op==SEQ_MOD_UP){if(!v||(o->modifiers&v)!=v)return false;o->modifiers&=(uint8_t)~v;return true;}
 if(!key_code(v)||(op!=SEQ_KEY_DOWN&&op!=SEQ_KEY_UP))return false;
 unsigned i=0;while(i<6&&o->keys[i]!=v)i++;
 if(op==SEQ_KEY_UP){if(i==6)return false;o->keys[i]=0;return true;}
 if(i!=6)return false;
 for(i=0;i<6;i++)if(!o->keys[i]){o->keys[i]=v;return true;}
 return false;
}
static bool sequence_valid(const Binding *b){
 Output o={0};bool action=false,wait=false;
 if(!b->length||b->gap_ms<10||(b->modifiers&~SEQ_GUARD_FACE))return false;
 for(uint8_t i=0;i<b->length;){
   uint8_t op=b->code[i],n=step_size(op);
   if(i+n>b->length||op>SEQ_WAIT)return false;
   if((b->modifiers&SEQ_GUARD_FACE)&&op!=SEQ_WAIT&&op!=LT&&op!=RT&&op!=SEQ_PAD_UP+LT&&op!=SEQ_PAD_UP+RT)return false;
   if(op==SEQ_WAIT){
     if(!action||wait||i+n==b->length||b->code[i+1]<10)return false;
     wait=true;
   }else{
     if(!sequence_step(&o,b->code+i))return false;
     action=true;wait=false;
   }
   i+=n;
 }
 return action&&!wait;
}
void profile_init(Profile *p) {
  memset(p,0,sizeof(*p));
  for (uint8_t b=0;b<U2W_BUTTONS;b++) {
    Binding *a=&p->map[0][b]; a->kind=pad_code(b)?PAD_CHORD:DISABLED;
    if(a->kind==PAD_CHORD){a->length=1;a->code[0]=b;a->gap_ms=35;}
  }
}
bool binding_valid(const Binding *a,uint8_t l,uint8_t b) {
    if(a->kind>SEQUENCE||a->length>U2W_CHORD_MAX|| (l==0&&a->kind==INHERIT)) return false;
    if ((b==STAR||b==HOME) && (l==0 ? a->kind!=DISABLED : (a->kind!=DISABLED&&a->kind!=INHERIT))) return false;
    if(a->kind==PAD_CHORD){
      uint32_t seen=0;
      if(!a->length||a->modifiers||(a->length>1&&!a->gap_ms)) return false;
      for(uint8_t i=0;i<a->length;i++){uint8_t k=a->code[i];if(!pad_code(k)||(seen&BIT(k)))return false;seen|=BIT(k);}
    } else if(a->kind==KEY_CHORD){
      if(a->length>6||(!a->length&&!a->modifiers)) return false;
      for(uint8_t i=0;i<a->length;i++){if(a->code[i]<4||a->code[i]>0xA4)return false;for(uint8_t j=0;j<i;j++)if(a->code[j]==a->code[i])return false;}
    } else if(a->kind==SEQUENCE){
      if(!sequence_valid(a))return false;
    } else {
      if(a->length||a->modifiers)return false;
      if((a->kind==LAYER_PL||a->kind==LAYER_PR) && (l!=0||b==STAR||b==HOME))return false;
    }
    return true;
}
bool profile_valid(const Profile *p) {
 for(uint8_t l=0;l<U2W_LAYERS;l++)for(uint8_t b=0;b<U2W_BUTTONS;b++)
   if(!binding_valid(&p->map[l][b],l,b))return false;
 return true;
}
void engine_reset(Engine *e){memset(e,0,sizeof(*e));}
static void profile_lookup(void *ctx,uint8_t l,uint8_t i,Binding *out){*out=((const Profile*)ctx)->map[l][i];}
static void add_key(Output *o,uint8_t k){
 if(!k)return;
 for(unsigned i=0;i<6;i++)if(o->keys[i]==k)return;
 for(unsigned i=0;i<6;i++)if(!o->keys[i]){o->keys[i]=k;return;}
 /* HID 6KRO overflow: do not silently send a different key combination. */
 memset(o->keys,1,sizeof(o->keys));
}
void engine_tick_lookup(Engine *e,BindingLookup lookup,void *ctx,uint32_t physical,uint32_t now,bool delivered,Output *o){
 uint32_t pressed=(physical&~e->prev)&MASK;
 physical &=MASK;
 uint8_t layer=0;
 memset(o,0,sizeof(*o));
 if(!e->initialized){
   for(uint8_t i=0;i<U2W_BUTTONS;i++){Binding b;lookup(ctx,0,i,&b);e->layer_kind[i]=b.kind;}
   e->initialized=1;
 }
 for(uint8_t i=0;i<U2W_BUTTONS;i++)if(physical&BIT(i)){
   if(e->layer_kind[i]==LAYER_PL)layer|=1;
   if(e->layer_kind[i]==LAYER_PR)layer|=2;
 }
 if(e->current_layer!=layer||!e->analog_identity){
   e->current_layer=layer; e->analog_identity=4;
   for(uint8_t k=LT;k<=RT;k++){
     Binding b;lookup(ctx,layer,k,&b);if(b.kind==INHERIT)lookup(ctx,0,k,&b);
     if(identity(&b,k))e->analog_identity|=(uint8_t)(1u<<(k-LT));
   }
 }
 e->active &= physical; e->inhibited &=physical;
 for(uint8_t i=0;i<U2W_BUTTONS;i++) if(pressed&BIT(i)){
   uint8_t k=e->layer_kind[i];
   if(k==LAYER_PL||k==LAYER_PR){e->inhibited|=BIT(i);continue;}
   e->count[i]=1; e->armed[i]=0;
   lookup(ctx,layer,i,&e->selected[i]);
   if(e->selected[i].kind==INHERIT)lookup(ctx,0,i,&e->selected[i]);
   if(e->selected[i].kind==SEQUENCE)e->count[i]=step_size(e->selected[i].code[0]);
   e->active|=BIT(i);
 }
 /* Optional trigger-sequence safety: a face/direction press that begins
  * before the target trigger state is delivered is dropped until released.
  * Never let such an early press fire on the wrong XHB or after cancellation.
  * Keyboard bindings and analog sticks are independent. */
 bool guard=false;
 for(uint8_t i=0;i<U2W_BUTTONS;i++)if((e->active&BIT(i))&&!(e->inhibited&BIT(i))){
   const Binding *b=&e->selected[i];
   if(b->kind==SEQUENCE&&(b->modifiers&SEQ_GUARD_FACE)){
     if(e->count[i]==b->length&&delivered&&!(pressed&BIT(i)))e->armed[i]=1;
     if(e->count[i]<b->length||!e->armed[i])guard=true;
   }
 }
 if(guard){
   const uint32_t face=BIT(A)|BIT(B)|BIT(X)|BIT(Y)|BIT(UP)|BIT(DOWN)|BIT(LEFT)|BIT(RIGHT);
   for(uint8_t i=0;i<U2W_BUTTONS;i++)if(e->active&BIT(i)){
     const Binding *b=&e->selected[i];
     if(b->kind==PAD_CHORD){
       for(uint8_t j=0;j<b->length;j++)if(face&BIT(b->code[j]))e->inhibited|=BIT(i);
     }else if(b->kind==SEQUENCE){
       for(uint8_t j=0;j<b->length;j+=step_size(b->code[j]))
         if(b->code[j]<32&&(face&BIT(b->code[j])))e->inhibited|=BIT(i);
     }
   }
 }
 for(uint8_t i=0;i<U2W_BUTTONS;i++) if((e->active&BIT(i))&&!(e->inhibited&BIT(i))){
   const Binding *b=&e->selected[i];
   if(b->kind==PAD_CHORD||b->kind==SEQUENCE){
     uint8_t n=e->count[i],delay=b->gap_ms;
     /* The optional wait opcode overrides the next transition interval. */
     if(b->kind==SEQUENCE&&n<b->length&&b->code[n]==SEQ_WAIT){delay=b->code[n+1];n+=2;}
     if(e->count[i]<b->length&&!(pressed&BIT(i))){
       if(delivered&&!e->armed[i]){e->armed[i]=1;e->next_ms[i]=now+delay;}
       if(e->armed[i]&&(int32_t)(now-e->next_ms[i])>=0){
         e->count[i]=n+(b->kind==SEQUENCE?step_size(b->code[n]):1);e->armed[i]=0;
       }
     }
     if(b->kind==PAD_CHORD){
       for(uint8_t j=0;j<e->count[i]&&j<b->length;j++)o->pad|=BIT(b->code[j]);
     }else{
       Output local={0};
       for(uint8_t j=0;j<e->count[i];){
         uint8_t op=b->code[j];
         if(op!=SEQ_WAIT)(void)sequence_step(&local,b->code+j);
         j+=step_size(op);
       }
       o->pad|=local.pad;o->modifiers|=local.modifiers;
       for(uint8_t j=0;j<6;j++)add_key(o,local.keys[j]);
     }
   }else if(b->kind==KEY_CHORD){
     o->modifiers|=b->modifiers;
     for(uint8_t j=0;j<b->length;j++)add_key(o,b->code[j]);
   }
 }
 e->prev=physical;
}
void engine_tick(Engine *e,const Profile *p,uint32_t physical,uint32_t now,bool delivered,Output *o){engine_tick_lookup(e,profile_lookup,(void*)p,physical,now,delivered,o);}
void capture_reset(Capture *c){memset(c,0,sizeof(*c));}
void capture_update(Capture *c,uint32_t physical){
 physical&=MASK; uint32_t dropped=c->previous&~physical, added=physical&~c->previous;
 for(unsigned i=0;i<c->len;){if(dropped&BIT(c->order[i])){for(unsigned j=i+1;j<c->len;j++)c->order[j-1]=c->order[j];c->len--;}else i++;}
 c->ambiguous&=physical;
 uint32_t sources=added&((BIT(RIGHT+1)-1)&~BIT(STAR));
 if(sources&&(sources&(sources-1)))c->ambiguous|=sources;
 for(uint8_t i=0;i<U2W_BUTTONS;i++)if((added&BIT(i))&&i!=STAR)c->order[c->len++]=i;
 /* Keep release edges for the existing Square gesture, when one physical
  * extra button is held before the recorded taps. No invented ordering. */
 uint32_t extras=physical&(BIT(PL)|BIT(PR)|BIT(L4)|BIT(R4));
 if(!extras||(extras&(extras-1))){c->target=0;c->event_len=0;c->had_release=0;c->invalid=0;}
 else {
   uint8_t target=PL;while(!(extras&BIT(target)))target++;
   uint32_t padmask=(BIT(RIGHT+1)-1)&~(BIT(STAR)|BIT(HOME));
   if(c->target!=target){
     c->target=target;c->event_len=0;c->had_release=0;
     c->invalid=(c->previous&padmask)!=0;
   }
   uint32_t edges=(added|dropped)&padmask;
   if(dropped&padmask)c->had_release=1;
   if(edges&&(edges&(edges-1)))c->invalid=1;
   if(edges&&!c->invalid){
     if(c->event_len==U2W_CHORD_MAX)c->invalid=1;
     else{
       uint8_t k=0;while(!(edges&BIT(k)))k++;
       c->events[c->event_len++]=(uint8_t)(k|((dropped&BIT(k))?SEQ_PAD_UP:0));

     }
   }
 }
 c->previous=physical;c->held=physical;
}
bool capture_binding(const Capture *c,uint8_t dest,uint8_t gap,Binding *out){
 if(dest<PL||dest>=U2W_BUTTONS||!(c->held&BIT(dest))||!(c->held&BIT(STAR)))return false;
 if(c->target==dest&&c->had_release){
   if(c->invalid||!c->event_len)return false;
   Binding seq={.kind=SEQUENCE,.length=c->event_len,.gap_ms=gap};
   memcpy(seq.code,c->events,c->event_len);
   if(!binding_valid(&seq,0,dest))return false;
   *out=seq;return true;
 }
 Binding b={.kind=PAD_CHORD,.gap_ms=gap};
 uint32_t chosen=0;
 for(uint8_t i=0;i<c->len;i++){uint8_t k=c->order[i];if(k==dest)continue;
   if(!pad_code(k)||b.length>=U2W_CHORD_MAX)return false;
   b.code[b.length++]=k;chosen|=BIT(k);
 }
 uint32_t uncertain=c->ambiguous&chosen;
 if(!b.length||(uncertain&&(uncertain&(uncertain-1)))||(b.length>1&&!gap))return false;
 *out=b;return true;
}
