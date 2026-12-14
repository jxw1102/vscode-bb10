#include <EGL/egl.h>
#include <screen/screen.h>
#include <stdio.h>

int main(void) {
    screen_context_t screen;
    if (screen_create_context(&screen, SCREEN_APPLICATION_CONTEXT) != 0) {
        perror("screen_create_context");
        return 1;
    }

    int status = 1;
    EGLDisplay display = eglGetDisplay(EGL_DEFAULT_DISPLAY);
    EGLint major, minor;
    if (display != EGL_NO_DISPLAY && eglInitialize(display, &major, &minor)) {
        printf("BB10_SCREEN_EGL_OK %d.%d\n", (int)major, (int)minor);
        eglTerminate(display);
        status = 0;
    } else {
        fprintf(stderr, "EGL initialization failed: 0x%x\n", (unsigned)eglGetError());
    }
    screen_destroy_context(screen);
    return status;
}
