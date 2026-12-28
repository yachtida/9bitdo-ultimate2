#ifndef NINEBIT_RF_KEYBOARD_H
#define NINEBIT_RF_KEYBOARD_H
#include <stdint.h>
/* Negotiated v1 extension to the stock 19-byte 2.4G stick packet. Length 31 is
 * already supported by the stock radio. Not compatible with upstream IMU extension.
 * Stock checksum bytes 17/18 cover bytes 0..16 plus all extension bytes.
 * Every custom pad report carries a complete keyboard snapshot. */
enum { KB_CAP=0xc2, KB_ACK_OFF=5, KB_BASE=19, KB_LEN=31, KB_TAG=0x4b, KB_VER=1 };
typedef struct {uint8_t modifiers,reserved,keys[6];} Keyboard;
static inline uint16_t kb_sum(const uint8_t *p,unsigned start,unsigned end){
 uint16_t n=0;for(unsigned i=start;i<end;i++)n+=p[i];return n;
}
static inline void kb_pack(uint8_t *p,const Keyboard *k,uint8_t sequence){
 p[19]=KB_TAG;p[20]=KB_VER;p[21]=sequence;p[22]=0;
 const uint8_t *s=(const uint8_t *)k;for(unsigned i=0;i<8;i++)p[23+i]=s[i];
 uint16_t n=kb_sum(p,0,17)+kb_sum(p,19,31);p[17]=(uint8_t)n;p[18]=(uint8_t)(n>>8);
}
/* On success restore exact stock checksum and copy the validated keyboard state. */
static inline int kb_unpack(uint8_t *p,Keyboard *k){
 if(p[19]!=KB_TAG||p[20]!=KB_VER||p[22]||p[24])return 0;
 uint16_t s=kb_sum(p,0,17);
 if((uint16_t)(s+kb_sum(p,19,31))!=(uint16_t)(p[17]|((uint16_t)p[18]<<8)))return 0;
 for(unsigned i=25;i<31;i++)if(p[i]>0xa4)return 0;
 uint8_t *d=(uint8_t *)k;for(unsigned i=0;i<8;i++)d[i]=p[23+i];
 p[17]=(uint8_t)s;p[18]=(uint8_t)(s>>8);return 1;
}
#endif
