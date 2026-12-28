#include <assert.h>
#include <string.h>
#include <stdio.h>
#define HOST_TEST
#include "../firmware/receiver/keyboard_rx.c"
volatile uint8_t *test_rx_buf;
volatile uint8_t test_rx_len,test_rx_ready,test_ack[8],test_mode,test_usb_state,test_irq,test_ep2_ctrl;
volatile uint32_t test_tick;
volatile RxState test_state;
static Keyboard sent;
static int allow_rx,sends,stockpoll;
void stock_rx_stick(void){test_rx_ready=(uint8_t)allow_rx;}
void stock_usb_poll(void){stockpoll++;}
void test_usb_send(const volatile Keyboard *k){ const volatile uint8_t *s=(const volatile uint8_t *)k;for(unsigned i=0;i<8;i++)((uint8_t*)&sent)[i]=s[i];sends++; }
static uint8_t buffer[36];
static void report(Keyboard k,uint8_t seq){
  memset(buffer,0,sizeof buffer);buffer[5]=0x70;for(int i=6;i<22;i++)buffer[i]=(uint8_t)i;
  kb_pack(buffer+5,&k,seq);test_rx_buf=buffer;test_rx_len=31;keyboard_rx();
}
int main(void){
 Keyboard k={.modifiers=2,.keys={30,31}},z={0};
 uint8_t pkt[31]={0x70,1,2},original[19];
 uint16_t sum=kb_sum(pkt,0,17);pkt[17]=(uint8_t)sum;pkt[18]=(uint8_t)(sum>>8);memcpy(original,pkt,19);
 kb_pack(pkt,&k,255);Keyboard out={0};assert(kb_unpack(pkt,&out));assert(!memcmp(&k,&out,sizeof k));assert(!memcmp(pkt,original,19));
 kb_pack(pkt,&k,0);pkt[25]^=1;assert(!kb_unpack(pkt,&out));
 test_mode=0;test_usb_state=2;test_irq=1;allow_rx=1;
 keyboard_poll();assert(!sends&&stockpoll);
 report(k,1);assert(test_ack[5]==KB_CAP);assert(test_state.dirty);
 test_ep2_ctrl=1;keyboard_poll();assert(!sends&&test_state.dirty&&test_irq==1);
 test_ep2_ctrl=0;keyboard_poll();assert(sends==1&&!memcmp(&sent,&k,8));
 report(z,2);keyboard_poll();assert(sends==2&&!memcmp(&sent,&z,8));
 report(k,3);keyboard_poll();assert(sends==3);
 test_tick+=3200001;test_ep2_ctrl=1;keyboard_poll();assert(sends==3&&test_state.dirty);
 test_ep2_ctrl=0;keyboard_poll();assert(sends==4&&!memcmp(&sent,&z,8));keyboard_poll();assert(sends==4);
 allow_rx=0;report(k,4);keyboard_poll();assert(sends==4);
 test_mode=1;allow_rx=1;report(k,5);keyboard_poll();assert(!test_ack[5]&&sends==4);
 puts("RF/keyboard: checksum, stock packet restoration, negotiation, USB busy, release, loss checks passed");
}
