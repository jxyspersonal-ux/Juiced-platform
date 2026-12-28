#pragma once

#include <termios.h>

// This is a strict observational policy: it accepts only an already-configured
// TTY whose line discipline will not translate, strip, buffer canonically, or
// locally consume bytes. It never changes termios settings.
inline bool ts58_termios_is_byte_preserving(const termios& settings) {
    tcflag_t input_forbidden = 0;
#ifdef IGNBRK
    input_forbidden |= IGNBRK;
#endif
#ifdef BRKINT
    input_forbidden |= BRKINT;
#endif
#ifdef IGNPAR
    input_forbidden |= IGNPAR;
#endif
#ifdef PARMRK
    input_forbidden |= PARMRK;
#endif
#ifdef INPCK
    input_forbidden |= INPCK;
#endif
#ifdef ISTRIP
    input_forbidden |= ISTRIP;
#endif
#ifdef INLCR
    input_forbidden |= INLCR;
#endif
#ifdef IGNCR
    input_forbidden |= IGNCR;
#endif
#ifdef ICRNL
    input_forbidden |= ICRNL;
#endif
#ifdef IUCLC
    input_forbidden |= IUCLC;
#endif
#ifdef IXON
    input_forbidden |= IXON;
#endif
#ifdef IXOFF
    input_forbidden |= IXOFF;
#endif
#ifdef IXANY
    input_forbidden |= IXANY;
#endif

    tcflag_t local_forbidden = 0;
#ifdef ECHO
    local_forbidden |= ECHO;
#endif
#ifdef ECHONL
    local_forbidden |= ECHONL;
#endif
#ifdef ICANON
    local_forbidden |= ICANON;
#endif
#ifdef ISIG
    local_forbidden |= ISIG;
#endif
#ifdef IEXTEN
    local_forbidden |= IEXTEN;
#endif

    return (settings.c_iflag & input_forbidden) == 0 &&
           (settings.c_oflag & OPOST) == 0 &&
           (settings.c_lflag & local_forbidden) == 0 &&
           (settings.c_cflag & CREAD) != 0;
}
