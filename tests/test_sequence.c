#include "../core/remap.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define B(i) (1u<<(i))
static Profile p;static Engine e;static Output o;
static void tick(uint32_t physical,uint32_t ms,bool delivered){engine_tick(&e,&p,physical,ms,delivered,&o);}
static Binding seq(uint8_t n,uint8_t flags,const uint8_t *c){
 Binding x={.kind=SEQUENCE,.length=n,.gap_ms=35,.modifiers=flags};memcpy(x.code,c,n);return x;
}
int main(void){
 profile_init(&p);
 p.map[0][R4]=seq(3,SEQ_GUARD_FACE,(uint8_t[]){RT,SEQ_PAD_UP+RT,RT});
 p.map[0][L4]=seq(2,SEQ_GUARD_FACE,(uint8_t[]){LT,RT});
 assert(profile_valid(&p));
 engine_reset(&e);
 tick(B(R4),0,false);assert(o.pad==B(RT));
 tick(B(R4),100,false);assert(o.pad==B(RT));/* no acknowledgement */
 tick(B(R4)|B(A),101,true);assert(o.pad==B(RT));/* early face blocked */
 tick(B(R4)|B(A),135,false);assert(o.pad==B(RT));
 tick(B(R4)|B(A),136,false);assert(!o.pad);
 tick(B(R4)|B(A),400,false);assert(!o.pad);/* release not acknowledged */
 tick(B(R4)|B(A),401,true);assert(!o.pad);
 tick(B(R4)|B(A),436,false);assert(o.pad==B(RT));
 tick(B(R4)|B(A),437,true);assert(o.pad==B(RT));/* early press must not reappear */
 tick(B(R4),438,false);assert(o.pad==B(RT));
 tick(B(R4)|B(A),439,false);assert(o.pad==(B(RT)|B(A)));
 tick(B(R4),10000,true);assert(o.pad==B(RT));/* hold forever, never loop */
 tick(0,10001,false);assert(!o.pad);
 /* Releasing the initiating button during either intermediate state cancels. */
 engine_reset(&e);tick(B(R4)|B(A),0,false);assert(o.pad==B(RT));
 tick(B(A),1,true);assert(!o.pad);
 tick(B(A),1000,true);assert(!o.pad);
 tick(0,1001,true);tick(B(A),1002,true);assert(o.pad==B(A));tick(0,1003,true);
 engine_reset(&e);tick(B(R4),0,false);tick(B(R4),1,true);tick(B(R4),36,false);assert(!o.pad);
 tick(0,37,true);tick(0,100,true);assert(!o.pad);
 /* Other trigger order, including wrap-around-safe deadline. */
 engine_reset(&e);tick(B(L4),0xfffffff0u,false);assert(o.pad==B(LT));
 tick(B(L4),0xfffffff1u,true);tick(B(L4),19,false);assert(o.pad==B(LT));
 tick(B(L4),20,false);assert(o.pad==(B(LT)|B(RT)));tick(0,21,false);assert(!o.pad);
 /* Explicit wait, mixed pad and keyboard, modifiers, release ownership. */
 p.map[0][PL]=seq(12,0,(uint8_t[]){SEQ_MOD_DOWN,1,SEQ_KEY_DOWN,30,SEQ_WAIT,80,SEQ_KEY_UP,30,SEQ_MOD_UP,1,LT,RT});
 p.map[0][PR]=(Binding){.kind=KEY_CHORD,.length=1,.code={30}};
 assert(profile_valid(&p));engine_reset(&e);
 tick(B(PL),0,false);assert(o.modifiers==1&&!o.keys[0]);
 tick(B(PL),1,true);tick(B(PL),36,false);assert(o.keys[0]==30&&o.modifiers==1);
 tick(B(PL)|B(PR),37,true);assert(o.keys[0]==30);
 tick(B(PL)|B(PR),116,false);assert(o.keys[0]==30);
 tick(B(PL)|B(PR),117,false);assert(o.keys[0]==30); /* PR still owns key */
 tick(B(PL),118,true);assert(!o.keys[0]&&o.modifiers==1);
 tick(B(PL),153,false);assert(!o.modifiers);
 tick(B(PL),154,true);tick(B(PL),189,false);assert(o.pad==B(LT));
 tick(B(PL),190,true);tick(B(PL),225,false);assert(o.pad==(B(LT)|B(RT)));
 tick(0,226,false);assert(!o.pad&&!o.modifiers&&!o.keys[0]);
 /* Layer source is arbitrary, binding is latched across release/change. */
 profile_init(&p);p.map[0][LB].kind=LAYER_PL;p.map[0][LB].length=0;
 p.map[1][A]=(Binding){.kind=KEY_CHORD,.length=1,.code={31},.modifiers=4};
 p.map[1][RT]=(Binding){.kind=KEY_CHORD,.length=1,.code={32}};
 assert(profile_valid(&p));engine_reset(&e);
 tick(B(LB)|B(A),0,false);assert(!o.pad&&o.keys[0]==31&&o.modifiers==4&&!(e.analog_identity&2));
 tick(B(A),1,true);assert(o.keys[0]==31&&(e.analog_identity&2));
 tick(0,2,true);assert(!o.keys[0]);
 /* Hardware Square registration detects the actual release/repress sequence. */
 Capture c;Binding b;capture_reset(&c);
 capture_update(&c,B(R4));capture_update(&c,B(R4)|B(RT));capture_update(&c,B(R4));
 capture_update(&c,B(R4)|B(RT));capture_update(&c,B(R4)|B(RT)|B(STAR));
 assert(capture_binding(&c,R4,35,&b)&&b.kind==SEQUENCE&&b.length==3&&b.code[1]==SEQ_PAD_UP+RT);
 capture_reset(&c);capture_update(&c,B(R4));capture_update(&c,B(R4)|B(RT)|B(LT));
 capture_update(&c,B(R4));capture_update(&c,B(R4)|B(RT)|B(STAR));assert(!capture_binding(&c,R4,35,&b));
 /* Malformed payloads, illegal up, invalid guards, invalid waits. */
 b=seq(1,0,(uint8_t[]){SEQ_KEY_DOWN});assert(!binding_valid(&b,0,R4));
 b=seq(1,0,(uint8_t[]){SEQ_PAD_UP+RT});assert(!binding_valid(&b,0,R4));
 b=seq(2,SEQ_GUARD_FACE,(uint8_t[]){SEQ_KEY_DOWN,30});assert(!binding_valid(&b,0,R4));
 b=seq(3,0,(uint8_t[]){RT,SEQ_WAIT,35});assert(!binding_valid(&b,0,R4));
 b=seq(2,0,(uint8_t[]){RT,RT});assert(!binding_valid(&b,0,R4));
 b=seq(4,0,(uint8_t[]){RT,SEQ_WAIT,5,LT});assert(!binding_valid(&b,0,R4));
 puts("sequence: double tap hold, ACK, guard, cancellation, wrap, mixed keys, ownership, layers, Square capture and validation passed");
}
