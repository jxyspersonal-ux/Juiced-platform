#include <cassert>
#include <termios.h>

#include "ts58_termios_policy.h"

static termios raw_settings() {
    termios settings{};
    settings.c_cflag = CS8 | CREAD | CLOCAL;
    return settings;
}

int main() {
    const termios raw = raw_settings();
    assert(ts58_termios_is_byte_preserving(raw));

#ifdef IGNBRK
    termios ignore_break = raw;
    ignore_break.c_iflag |= IGNBRK;
    assert(!ts58_termios_is_byte_preserving(ignore_break));
#endif
#ifdef BRKINT
    termios break_interrupt = raw;
    break_interrupt.c_iflag |= BRKINT;
    assert(!ts58_termios_is_byte_preserving(break_interrupt));
#endif
#ifdef IGNPAR
    termios ignore_parity_error = raw;
    ignore_parity_error.c_iflag |= IGNPAR;
    assert(!ts58_termios_is_byte_preserving(ignore_parity_error));
#endif
#ifdef PARMRK
    termios parity_marking = raw;
    parity_marking.c_iflag |= PARMRK;
    assert(!ts58_termios_is_byte_preserving(parity_marking));
#endif
#ifdef INPCK
    termios parity_checking = raw;
    parity_checking.c_iflag |= INPCK;
    assert(!ts58_termios_is_byte_preserving(parity_checking));
#endif
#ifdef ISTRIP
    termios stripped = raw;
    stripped.c_iflag |= ISTRIP;
    assert(!ts58_termios_is_byte_preserving(stripped));
#endif
#ifdef INLCR
    termios translated_newline = raw;
    translated_newline.c_iflag |= INLCR;
    assert(!ts58_termios_is_byte_preserving(translated_newline));
#endif
#ifdef IGNCR
    termios ignored_carriage_return = raw;
    ignored_carriage_return.c_iflag |= IGNCR;
    assert(!ts58_termios_is_byte_preserving(ignored_carriage_return));
#endif
#ifdef ICRNL
    termios carriage_to_newline = raw;
    carriage_to_newline.c_iflag |= ICRNL;
    assert(!ts58_termios_is_byte_preserving(carriage_to_newline));
#endif
#ifdef IUCLC
    termios lowercase_translation = raw;
    lowercase_translation.c_iflag |= IUCLC;
    assert(!ts58_termios_is_byte_preserving(lowercase_translation));
#endif
#ifdef IXON
    termios software_output_flow_control = raw;
    software_output_flow_control.c_iflag |= IXON;
    assert(!ts58_termios_is_byte_preserving(software_output_flow_control));
#endif
#ifdef IXOFF
    termios software_input_flow_control = raw;
    software_input_flow_control.c_iflag |= IXOFF;
    assert(!ts58_termios_is_byte_preserving(software_input_flow_control));
#endif
#ifdef IXANY
    termios any_byte_restarts_output = raw;
    any_byte_restarts_output.c_iflag |= IXANY;
    assert(!ts58_termios_is_byte_preserving(any_byte_restarts_output));
#endif
#ifdef ECHO
    termios echo = raw;
    echo.c_lflag |= ECHO;
    assert(!ts58_termios_is_byte_preserving(echo));
#endif
#ifdef ECHONL
    termios echo_newline = raw;
    echo_newline.c_lflag |= ECHONL;
    assert(!ts58_termios_is_byte_preserving(echo_newline));
#endif
#ifdef ICANON
    termios canonical = raw;
    canonical.c_lflag |= ICANON;
    assert(!ts58_termios_is_byte_preserving(canonical));
#endif
#ifdef ISIG
    termios signals = raw;
    signals.c_lflag |= ISIG;
    assert(!ts58_termios_is_byte_preserving(signals));
#endif
#ifdef IEXTEN
    termios extended_processing = raw;
    extended_processing.c_lflag |= IEXTEN;
    assert(!ts58_termios_is_byte_preserving(extended_processing));
#endif
    termios output_processed = raw;
    output_processed.c_oflag |= OPOST;
    assert(!ts58_termios_is_byte_preserving(output_processed));

    termios receiver_disabled = raw;
    receiver_disabled.c_cflag &= ~CREAD;
    assert(!ts58_termios_is_byte_preserving(receiver_disabled));
    return 0;
}
