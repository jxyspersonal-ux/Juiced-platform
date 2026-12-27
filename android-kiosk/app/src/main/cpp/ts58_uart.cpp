#include <jni.h>
#include <termios.h>
#include <fcntl.h>
#include <unistd.h>
#include <errno.h>
#include <stdio.h>
#include <stdint.h>
#include <vector>

static speed_t baud_constant(jint baud) {
    switch (baud) {
        case 115200: return B115200;
        default: return 0;
    }
}

extern "C" JNIEXPORT jlong JNICALL
Java_com_juiced_payments_hardware_Ts58ReadOnlySerialTransport_nativeOpen(
    JNIEnv* env, jclass, jstring path, jint baud) {
    const speed_t speed = baud_constant(baud);
    if (speed == 0) return 0;
    const char* chars = env->GetStringUTFChars(path, nullptr);
    if (!chars) return 0;
    int fd = open(chars, O_RDONLY | O_NOCTTY | O_NONBLOCK | O_CLOEXEC);
    env->ReleaseStringUTFChars(path, chars);
    if (fd < 0) return 0;

    termios tty{};
    if (tcgetattr(fd, &tty) != 0) { close(fd); return 0; }
    cfmakeraw(&tty);
    tty.c_cflag &= ~(CSIZE | PARENB | CSTOPB);
    tty.c_cflag |= (CS8 | CLOCAL | CREAD);
#ifdef CRTSCTS
    tty.c_cflag &= ~CRTSCTS;
#endif
    tty.c_cc[VMIN] = 0;
    tty.c_cc[VTIME] = 0;
    if (cfsetispeed(&tty, speed) != 0 || cfsetospeed(&tty, speed) != 0 ||
        tcsetattr(fd, TCSANOW, &tty) != 0) { close(fd); return 0; }
    return static_cast<jlong>(fd) + 1; // zero remains the invalid-handle sentinel
}

extern "C" JNIEXPORT jbyteArray JNICALL
Java_com_juiced_payments_hardware_Ts58ReadOnlySerialTransport_nativeRead(
    JNIEnv* env, jclass, jlong handle, jint maxBytes) {
    if (handle <= 0 || maxBytes < 1 || maxBytes > 512) return env->NewByteArray(0);
    const int fd = static_cast<int>(handle - 1);
    std::vector<jbyte> buffer(static_cast<size_t>(maxBytes));
    ssize_t n = read(fd, buffer.data(), buffer.size());
    if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) n = 0;
    if (n < 0) {
        const int read_error = errno;
        jclass io_exception = env->FindClass("java/io/IOException");
        if (io_exception != nullptr) {
            char message[96];
            snprintf(message, sizeof(message), "TS58 UART read failed (errno=%d)", read_error);
            env->ThrowNew(io_exception, message);
        }
        return nullptr;
    }
    jbyteArray out = env->NewByteArray(static_cast<jsize>(n));
    if (n > 0) env->SetByteArrayRegion(out, 0, static_cast<jsize>(n), buffer.data());
    return out;
}

extern "C" JNIEXPORT void JNICALL
Java_com_juiced_payments_hardware_Ts58ReadOnlySerialTransport_nativeClose(
    JNIEnv*, jclass, jlong handle) {
    if (handle > 0) close(static_cast<int>(handle - 1));
}
