#include "remap.h"
#include <string.h>
#define BIT(i) (UINT32_C(1) << (i))
#define MASK ((UINT32_C(1)<<U2W_BUTTONS)-1)
static bool pad_code(uint8_t n) { return n <= RIGHT && n != STAR && n != HOME; } /* Star is reserved for on-pad registration. */
void profile_init(Profile *p) {
  memset(p,0,sizeof(*p));
  for (uint8_t b=0;b<U2W_BUTTONS;b++) {
    Binding *a=&p->map[0][b]; a->kind=pad_code(b)?PAD_CHORD:DISABLED;
    if(a->kind==PAD_CHORD){a->length=1;a->code[0]=b;a->gap_ms=35;}
  }
}
bool binding_valid(const Binding *a,uint8_t l,uint8_t b) {
    if(a->kind>LAYER_PR||a->length>U2W_CHORD_MAX|| (l==0&&a->kind==INHERIT)) return false;
    if ((b==STAR||b==HOME) && (l==0 ? a->kind!=DISABLED : (a->kind!=DISABLED&&a->kind!=INHERIT))) return false;
    if(a->kind==PAD_CHORD){
      uint32_t seen=0;
      if(!a->length||a->modifiers||(a->length>1&&!a->gap_ms)) return false;
      for(uint8_t i=0;i<a->length;i++){uint8_t k=a->code[i];if(!pad_code(k)||(seen&BIT(k)))return false;seen|=BIT(k);}
    } else if(a->kind==KEY_CHORD){
      if(a->length>6||(!a->length&&!a->modifiers)) return false;
      for(uint8_t i=0;i<a->length;i++){if(a->code[i]<4||a->code[i]>0xA4)return false;for(uint8_t j=0;j<i;j++)if(a->code[j]==a->code[i])return false;}
    } else {
      if(a->length||a->modifiers)return false;
      if((a->kind==LAYER_PL||a->kind==LAYER_PR) && (l!=0||b<PL))return false;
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
   for(uint8_t i=PL;i<U2W_BUTTONS;i++){Binding b;lookup(ctx,0,i,&b);e->layer_kind[i-PL]=b.kind;}
   e->initialized=1;
 }
 for(uint8_t i=PL;i<U2W_BUTTONS;i++)if(physical&BIT(i)){
   if(e->layer_kind[i-PL]==LAYER_PL)layer|=1;
   if(e->layer_kind[i-PL]==LAYER_PR)layer|=2;
 }
 e->active &= physical; e->inhibited &=physical;
 for(uint8_t i=0;i<U2W_BUTTONS;i++) if(pressed&BIT(i)){
   uint8_t k=i>=PL?e->layer_kind[i-PL]:DISABLED;
   if(k==LAYER_PL||k==LAYER_PR){e->inhibited|=BIT(i);continue;}
   e->layer_for[i]=layer; e->count[i]=1; e->armed[i]=0;
   lookup(ctx,layer,i,&e->selected[i]);
   if(e->selected[i].kind==INHERIT)lookup(ctx,0,i,&e->selected[i]);
   e->active|=BIT(i);
 }
 for(uint8_t i=0;i<U2W_BUTTONS;i++) if((e->active&BIT(i))&&!(e->inhibited&BIT(i))){
   const Binding *b=&e->selected[i];
   if(b->kind==PAD_CHORD){
     /* Only progress after prior state was actually delivered, not simply queued. */
     if(!(pressed&BIT(i)) && delivered && !e->armed[i]){e->armed[i]=1;e->next_ms[i]=now+b->gap_ms;}
     if(e->armed[i] && (int32_t)(now-e->next_ms[i])>=0 && e->count[i]<b->length && delivered){e->count[i]++;e->armed[i]=0;}
     for(uint8_t j=0;j<e->count[i]&&j<b->length;j++)o->pad|=BIT(b->code[j]);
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
 c->previous=physical;c->held=physical;
}
bool capture_binding(const Capture *c,uint8_t dest,uint8_t gap,Binding *out){
 if(dest<PL||dest>=U2W_BUTTONS||!(c->held&BIT(dest))||!(c->held&BIT(STAR)))return false;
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
