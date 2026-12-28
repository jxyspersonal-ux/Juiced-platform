#include <jni.h>
#include <termios.h>
#include <fcntl.h>
#include <unistd.h>
#include <errno.h>
#include <stdio.h>
#include <stdint.h>
#include <vector>
#include <new>
#include "ts58_termios_policy.h"

struct UartHandle {
    int fd;
};

static speed_t baud_constant(jint baud) {
    switch (baud) {
        case 115200: return B115200;
        default: return 0;
    }
}

static void throw_io_exception(JNIEnv* env, const char* operation, int error_number) {
    jclass exception_class = env->FindClass("java/io/IOException");
    if (exception_class == nullptr) return;
    char message[160];
    snprintf(message, sizeof(message), "TS58 UART %s failed (errno=%d)", operation, error_number);
    env->ThrowNew(exception_class, message);
}

extern "C" JNIEXPORT jlong JNICALL
Java_com_juiced_payments_hardware_Ts58ReadOnlySerialTransport_nativeOpen(
    JNIEnv* env, jclass, jstring path, jint baud) {
    const speed_t speed = baud_constant(baud);
    if (speed == 0) {
        throw_io_exception(env, "configuration (unsupported baud)", EINVAL);
        return 0;
    }
    const char* chars = env->GetStringUTFChars(path, nullptr);
    if (!chars) return 0;
    int fd = open(chars, O_RDONLY | O_NOCTTY | O_NONBLOCK | O_CLOEXEC);
    const int open_error = errno;
    env->ReleaseStringUTFChars(path, chars);
    if (fd < 0) {
        throw_io_exception(env, "open", open_error);
        return 0;
    }

    auto* state = new (std::nothrow) UartHandle{fd};
    if (!state) {
        close(fd);
        throw_io_exception(env, "allocate handle", ENOMEM);
        return 0;
    }
    termios current{};
    if (tcgetattr(fd, &current) != 0) {
        const int error_number = errno;
        close(fd);
        delete state;
        throw_io_exception(env, "inspect existing termios", error_number);
        return 0;
    }
    // Strictly observational: never call tcsetattr or alter the supplier's UART configuration.
    // Refuse capture unless the port is already configured for the documented 115200 8-N-1.
    const bool framing_matches = cfgetispeed(&current) == speed &&
        cfgetospeed(&current) == speed &&
        (current.c_cflag & CSIZE) == CS8 &&
        (current.c_cflag & PARENB) == 0 &&
        (current.c_cflag & CSTOPB) == 0;
    const bool byte_mode_matches = ts58_termios_is_byte_preserving(current);
    if (!framing_matches || !byte_mode_matches) {
        close(fd);
        delete state;
        throw_io_exception(env, "verify existing 115200 8-N-1 byte-preserving settings (no settings changed)", EINVAL);
        return 0;
    }
    return reinterpret_cast<jlong>(state);
}

extern "C" JNIEXPORT jbyteArray JNICALL
Java_com_juiced_payments_hardware_Ts58ReadOnlySerialTransport_nativeRead(
    JNIEnv* env, jclass, jlong handle, jint maxBytes) {
    if (handle == 0 || maxBytes < 1 || maxBytes > 512) {
        throw_io_exception(env, "read arguments", EINVAL);
        return nullptr;
    }
    auto* state = reinterpret_cast<UartHandle*>(handle);
    if (state->fd < 0) {
        throw_io_exception(env, "read closed handle", EBADF);
        return nullptr;
    }
    std::vector<jbyte> buffer(static_cast<size_t>(maxBytes));
    ssize_t n = read(state->fd, buffer.data(), buffer.size());
    if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) n = 0;
    if (n < 0) {
        const int read_error = errno;
        throw_io_exception(env, "read", read_error);
        return nullptr;
    }
    jbyteArray out = env->NewByteArray(static_cast<jsize>(n));
    if (out == nullptr) return nullptr;
    if (n > 0) env->SetByteArrayRegion(out, 0, static_cast<jsize>(n), buffer.data());
    return out;
}

extern "C" JNIEXPORT void JNICALL
Java_com_juiced_payments_hardware_Ts58ReadOnlySerialTransport_nativeClose(
    JNIEnv* env, jclass, jlong handle) {
    if (handle == 0) return;
    auto* state = reinterpret_cast<UartHandle*>(handle);
    int close_error = 0;
    if (state->fd >= 0 && close(state->fd) != 0) close_error = errno;
    state->fd = -1;
    delete state;
    if (close_error != 0) {
        throw_io_exception(env, "close", close_error);
    }
}
