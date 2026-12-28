#ifndef NINEBIT_RAW_BRIDGE_H
#define NINEBIT_RAW_BRIDGE_H
#include "../../core/remap.h"
/* Logical-to-matrix map from v1.10 scanner 0x54a8..0x5620 and
 * receiver XInput converter 0x69d0. Extra button left/right identities
 * follow stock Switch conversion; verify on hardware before release.
 * Home power/mode and Square registration reserved by the stock controller. */
static const uint8_t RAW_BITS[U2W_BUTTONS]={13,12,4,5,10,11,19,20,1,2,3,0,27,28,9,8,7,6,25,26,21,30};
#define LOGICAL_BIT(i) (UINT32_C(1)<<(i))
#define RAW_REMAP_MASK (UINT32_C(0x0000ffff)| (UINT32_C(1)<<19) | (UINT32_C(1)<<20) | (UINT32_C(1)<<21) | (UINT32_C(1)<<25) | (UINT32_C(1)<<26) | (UINT32_C(1)<<30))
static inline uint32_t logical_input(uint32_t raw,uint16_t analog){
 uint32_t out=0;
 for(unsigned i=0;i<U2W_BUTTONS;i++){
  if(raw&(UINT32_C(1)<<RAW_BITS[i]))out|=LOGICAL_BIT(i);
 }
 if((analog&255u)>77u)out|=LOGICAL_BIT(LT);
 if((analog>>8)>77u)out|=LOGICAL_BIT(RT);
 return out;
}
static inline uint32_t raw_output(uint32_t stock,uint32_t logical){
 uint32_t out=stock&~RAW_REMAP_MASK;
 for(unsigned i=0;i<RIGHT+1;i++){
  if(i==STAR||i==HOME||i==LT||i==RT)continue; /* analog trigger reports handled separately */
  if(logical&LOGICAL_BIT(i))out|=UINT32_C(1)<<RAW_BITS[i];
 }
 return out;
}
#endif
