/* Experimental receiver v1.06 candidate, not hardware-tested or approved for flashing.
 * Based on proven upstream stick/IMU hook locations (ClosetPie107, MIT).
 * Stock XInput config already declares USB boot keyboard report ID 1 on IN EP2.
 * RF IRQ only publishes accepted packet; main loop performs USB operations. */
#include "../shared/keyboard_rf.h"
typedef struct {
 uint32_t tick;
 uint8_t magic,dirty;
 Keyboard latest;
} RxState;
#ifdef HOST_TEST
extern volatile uint8_t *test_rx_buf;
extern volatile uint8_t test_rx_len,test_rx_ready,test_ack[],test_mode,test_usb_state,test_irq,test_ep2_ctrl;
extern volatile uint32_t test_tick;
extern volatile RxState test_state;
extern void test_usb_send(const volatile Keyboard *k);
#define RX_BUF test_rx_buf
#define RX_LEN test_rx_len
#define RX_READY test_rx_ready
#define ACK test_ack
#define MODE test_mode
#define USB_STATE test_usb_state
#define IRQ test_irq
#define CTRL test_ep2_ctrl
#define TICK test_tick
#define STATE (&test_state)
#else
#define U8(a) (*(volatile uint8_t *)(a))
#define RX_BUF (*(uint8_t *volatile *)0x008432b8u)
#define RX_LEN U8(0x008432c9u)
#define RX_READY U8(0x008432a4u)
#define ACK ((volatile uint8_t *)0x008436e4u)
#define MODE U8(0x0084307cu)
#define USB_STATE U8(0x008433edu)
#define IRQ U8(0x00800643u)
#define CTRL U8(0x00800122u)
#define TICK (*(volatile uint32_t *)0x00800740u)
#define STATE ((volatile RxState *)0x00843bf0u)
#endif
extern void stock_rx_stick(void);
extern void stock_usb_poll(void);
void keyboard_rx(void){
 Keyboard k;
 int have=0;
 if(MODE==0u){
  ACK[KB_ACK_OFF]=KB_CAP;
  if(RX_LEN==KB_LEN)have=kb_unpack((uint8_t *)RX_BUF+5,&k);
 }else ACK[KB_ACK_OFF]=0;
 stock_rx_stick();
 if(have&&RX_READY==1u){
  const uint8_t *s=(const uint8_t *)&k;
  volatile uint8_t *d=(volatile uint8_t *)&STATE->latest;
  for(unsigned i=0;i<8;i++)d[i]=s[i];
  STATE->tick=TICK;STATE->magic=KB_CAP;STATE->dirty=1;
 }
}
void keyboard_poll(void){
 stock_usb_poll();
 if(STATE->magic!=KB_CAP)return;
 if(MODE!=0u||USB_STATE!=2u){STATE->magic=0;return;}
 uint8_t irq=IRQ;IRQ=0;
 if((uint32_t)(TICK-STATE->tick)>3200000u){ /* 200ms @16 MHz: release keys on link loss */
  volatile uint8_t *p=(volatile uint8_t *)&STATE->latest;
  for(unsigned i=0;i<8;i++)p[i]=0;
  STATE->dirty=1;STATE->magic=0; /* restored if endpoint busy */
 }
 if(CTRL==0u&&STATE->dirty==1u){
#ifdef HOST_TEST
  test_usb_send(&STATE->latest);
#else
  U8(0x00800112u)=0;
  U8(0x0080011au)=1; /* Report ID 1 */
  const volatile uint8_t *p=(const volatile uint8_t *)&STATE->latest;
  for(unsigned i=0;i<8;i++)U8(0x0080011au)=p[i];
  CTRL=1;
#endif
  STATE->dirty=0;
 }else if(STATE->dirty==1u)STATE->magic=KB_CAP;
 IRQ=irq;
}
