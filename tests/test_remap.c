#include "../core/remap.h"
#include <assert.h>
#include <stdio.h>
#define B(i) (1u<<(i))
static Profile p;static Engine e;static Output o;
static void tick(uint32_t buttons,uint32_t ms,bool sent){engine_tick(&e,&p,buttons,ms,sent,&o);}
int main(void){
 profile_init(&p); assert(profile_valid(&p));
 engine_reset(&e); tick(B(A)|B(LT),0,0);assert(o.pad==(B(A)|B(LT)));tick(0,1,1);assert(!o.pad);
 Capture c; Binding b; capture_reset(&c);
 capture_update(&c,B(PL));capture_update(&c,B(PL)|B(RT));capture_update(&c,B(PL)|B(RT)|B(LT));capture_update(&c,B(PL)|B(RT)|B(LT)|B(STAR));
 assert(capture_binding(&c,PL,35,&b)&&b.length==2&&b.code[0]==RT&&b.code[1]==LT);
 p.map[0][PL]=b;engine_reset(&e);
 tick(B(PL),100,0);assert(o.pad==B(RT));
 tick(B(PL),150,0);assert(o.pad==B(RT)); /* not delivered yet */
 tick(B(PL),151,1);assert(o.pad==B(RT));tick(B(PL),185,1);assert(o.pad==B(RT));
 tick(B(PL),186,1);assert(o.pad==(B(LT)|B(RT)));
 tick(0,187,1);assert(!o.pad);
 capture_reset(&c);capture_update(&c,B(PR)|B(LT));capture_update(&c,B(PR)|B(LT)|B(RT));capture_update(&c,B(PR)|B(LT)|B(RT)|B(STAR));
 assert(capture_binding(&c,PR,35,&b)&&b.code[0]==LT&&b.code[1]==RT);
 capture_reset(&c);capture_update(&c,B(PL)|B(RT)|B(LT));capture_update(&c,B(PL)|B(RT)|B(LT)|B(STAR));assert(!capture_binding(&c,PL,35,&b));
 profile_init(&p);p.map[0][PL].kind=LAYER_PL;p.map[0][PR].kind=LAYER_PR;
 p.map[1][A]=(Binding){.kind=KEY_CHORD,.length=1,.code={30}};
 p.map[2][A]=(Binding){.kind=KEY_CHORD,.length=1,.code={31},.modifiers=2};
 p.map[3][A]=(Binding){.kind=KEY_CHORD,.length=1,.code={32}};
 assert(profile_valid(&p));engine_reset(&e);tick(B(PL)|B(A),0,0); assert(!o.pad&&o.keys[0]==30);
 tick(B(A),10,1);assert(o.keys[0]==30); /* latch until release */
 tick(0,11,1);assert(!o.keys[0]&&!o.pad);
 tick(B(PR)|B(A),12,1);assert(o.keys[0]==31&&o.modifiers==2);
 tick(0,13,1);assert(!o.keys[0]&&!o.modifiers);tick(B(PL)|B(PR)|B(A),14,1);assert(o.keys[0]==32);
 tick(B(PL)|B(PR)|B(A)|B(LB),15,1);assert(o.keys[0]==32&&o.pad==B(LB));
 tick(0,16,1);assert(!o.keys[0]&&!o.pad);
 p.map[1][A].length=7;assert(!profile_valid(&p));
 puts("remap: all input, capture, ordering, layer and release checks passed");
}
