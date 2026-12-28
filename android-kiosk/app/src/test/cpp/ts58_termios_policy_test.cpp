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

#ifdef ICANON
    termios canonical = raw;
    canonical.c_lflag |= ICANON;
    assert(!ts58_termios_is_byte_preserving(canonical));
#endif
#ifdef ICRNL
    termios translated_newline = raw;
    translated_newline.c_iflag |= ICRNL;
    assert(!ts58_termios_is_byte_preserving(translated_newline));
#endif
#ifdef ISTRIP
    termios stripped = raw;
    stripped.c_iflag |= ISTRIP;
    assert(!ts58_termios_is_byte_preserving(stripped));
#endif
#ifdef IXON
    termios software_flow_control = raw;
    software_flow_control.c_iflag |= IXON;
    assert(!ts58_termios_is_byte_preserving(software_flow_control));
#endif
    termios output_processed = raw;
    output_processed.c_oflag |= OPOST;
    assert(!ts58_termios_is_byte_preserving(output_processed));

    termios receiver_disabled = raw;
    receiver_disabled.c_cflag &= ~CREAD;
    assert(!ts58_termios_is_byte_preserving(receiver_disabled));
    return 0;
}
