/* Check of commands. See command_check.h. */
#include "command_check.h"

void cc_init(cc_state *c, const cc_limits *limits)
{
    *c = (cc_state){.limits = *limits};
}

cc_result cc_check(cc_state *c, uint64_t now, bool transmit, uint64_t received, int32_t value, int32_t from_car)
{
    const cc_limits *l = &c->limits;
    if (c->active && (now < c->used_at || now - c->used_at > l->oldest_us))
        c->active = false; /* the host paused: start again at the car's own value */
    if (!transmit) {
        c->active = false;
        return CC_OFF;
    }
    if (l->lowest >= l->highest || !l->change_per_s || !l->pause_us || l->oldest_us < l->pause_us)
        return CC_LIMITS;
    if (received > now || now - received > l->oldest_us)
        return CC_OLD;
    if (received <= c->received)
        return CC_USED;
    if (c->active && now - c->used_at < l->pause_us)
        return CC_EARLY;
    if (value < l->lowest || value > l->highest)
        return CC_RANGE;
    const int64_t change = (int64_t)value - (c->active ? c->value : from_car);
    const uint64_t time = c->active ? now - c->used_at : l->pause_us;
    if ((uint64_t)(change < 0 ? -change : change) > l->change_per_s * time / 1000000u)
        return CC_CHANGE;
    c->active = true;
    c->value = value;
    c->used_at = now;
    c->received = received;
    return CC_OK;
}
