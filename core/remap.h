#ifndef U2W_REMAP_H
#define U2W_REMAP_H
#include <stdint.h>
#include <stdbool.h>

enum { U2W_BUTTONS=22, U2W_LAYERS=4, U2W_CHORD_MAX=16 };
enum U2W_Button { A,B,X,Y,LB,RB,LT,RT,L3,R3,SELECT,START,STAR,HOME,UP,DOWN,LEFT,RIGHT,PL,PR,L4,R4 };
enum U2W_Kind { INHERIT, DISABLED, PAD_CHORD, KEY_CHORD, LAYER_PL, LAYER_PR, SEQUENCE };
/* Sequence opcodes fit the existing 16-byte binding payload. Each state transition
 * is acknowledged before timing the next one. The last state is held until release. */
enum U2W_Seq { SEQ_PAD_UP=0x20, SEQ_KEY_DOWN=0x40, SEQ_KEY_UP, SEQ_MOD_DOWN, SEQ_MOD_UP, SEQ_WAIT };
enum { SEQ_GUARD_FACE=1 };
/* Logical indices, independent of vendor raw matrix and wire representations. */
typedef struct { uint8_t kind, length, gap_ms, modifiers; uint8_t code[U2W_CHORD_MAX]; } Binding;
typedef struct { Binding map[U2W_LAYERS][U2W_BUTTONS]; } Profile;
typedef struct { uint32_t pad; uint8_t modifiers, keys[6]; } Output;
typedef struct {
  uint32_t prev, active, inhibited;
  uint8_t count[U2W_BUTTONS];
  uint32_t next_ms[U2W_BUTTONS];
  uint8_t armed[U2W_BUTTONS];
  Binding selected[U2W_BUTTONS]; /* resolved once at press edge */
  uint8_t layer_kind[U2W_BUTTONS], initialized, current_layer, analog_identity;
} Engine;
void profile_init(Profile *p);
bool binding_valid(const Binding *b,uint8_t layer,uint8_t button);
bool profile_valid(const Profile *p);
typedef void (*BindingLookup)(void *ctx,uint8_t layer,uint8_t button,Binding *out);
void engine_tick_lookup(Engine *e,BindingLookup lookup,void *ctx,uint32_t physical,uint32_t now_ms,bool previous_report_delivered,Output *out);
void engine_reset(Engine *e);
void engine_tick(Engine *e, const Profile *p, uint32_t physical, uint32_t now_ms, bool previous_report_delivered, Output *out);
/* Registration input: press-edge history is maintained separately from final held mask.
 * On Square/Map confirmation capture only the currently held sources other than destination.
 * Values pressed in same scan have no knowable order; reject ambiguous chord rather than invent order.
 */
typedef struct { uint32_t previous, held, ambiguous; uint8_t order[U2W_BUTTONS],len; uint8_t target, events[U2W_CHORD_MAX], event_len, invalid, had_release; } Capture;
void capture_reset(Capture *c);
void capture_update(Capture *c, uint32_t physical);
bool capture_binding(const Capture *c,uint8_t dest,uint8_t gap,Binding *out);
#endif
