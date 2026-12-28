#include "../firmware/controller/raw_bridge.h"
#include <assert.h>
#include <stdio.h>
int main(void){
 uint32_t in=logical_input((1u<<13)|(1u<<1)|(1u<<25),0x00ff);
 assert(in==(LOGICAL_BIT(A)|LOGICAL_BIT(L3)|LOGICAL_BIT(PL)|LOGICAL_BIT(LT)));
 assert(logical_input(0,0xff00)==LOGICAL_BIT(RT));
 assert(logical_input(0,0x4d4d)==0);
 assert(raw_output((1u<<25)|(1u<<13)|(1u<<28),LOGICAL_BIT(B)|LOGICAL_BIT(RT))==((1u<<28)|(1u<<12)));
 puts("raw bridge: matrix decoding, analog threshold and reserved bits passed");
}
