#ifndef NINEBIT_STORE_H
#define NINEBIT_STORE_H
#include "../../core/remap.h"
#include <stdbool.h>
#define STORE_FLASH_BASE 0x6b000u /* stock XInput mode 3, profile 3 (slot 2), macro 4 */
#define STORE_FLASH_SIZE 4096u
#define STORE_BODY_SIZE (U2W_LAYERS*U2W_BUTTONS*20u)
#define STORE_JOURNAL 1792u
typedef bool (*StoreRead)(void *ctx,uint32_t off,void *dst,uint16_t len);
typedef bool (*StoreWrite)(void *ctx,uint32_t off,const void *src,uint16_t len);
typedef struct{uint16_t next;uint8_t valid,mask;Binding extra[4];} Store;
bool store_open(Store*s,StoreRead read,void *ctx);
bool store_lookup(const Store*s,StoreRead read,void*ctx,uint8_t layer,uint8_t btn,Binding*out);
bool store_append(Store*s,StoreRead read,StoreWrite write,void*ctx,uint8_t target,const Binding*b);
#endif
