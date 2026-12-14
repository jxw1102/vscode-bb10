#include <errno.h>
#include <limits.h>
#include <screen/screen.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(void) {
    const char* home = getenv("HOME");
    if (!home || home[0] != '/' || chdir(home) != 0) {
        fputs("Unable to open the BB10 app home directory.\n", stderr);
        return EXIT_FAILURE;
    }
    if (!freopen("bb10-keyboard-layout.log", "w", stdout)) {
        perror("open keyboard layout log");
        return EXIT_FAILURE;
    }

    screen_context_t screen;
    if (screen_create_context(&screen, SCREEN_APPLICATION_CONTEXT) != 0) {
        int error = errno;
        printf("screen_create_context: %s (%d)\n", strerror(error), error);
        return EXIT_FAILURE;
    }

    char keymap[PATH_MAX] = {0};
    int status =
        screen_get_context_property_cv(screen, SCREEN_PROPERTY_KEYMAP, sizeof(keymap), keymap);
    if (status != 0) {
        int error = errno;
        printf("SCREEN_PROPERTY_KEYMAP: %s (%d)\n", strerror(error), error);
    } else if (!memchr(keymap, '\0', sizeof(keymap))) {
        puts("SCREEN_PROPERTY_KEYMAP: truncated");
        status = -1;
    } else if (!keymap[0]) {
        puts("SCREEN_PROPERTY_KEYMAP: empty");
    } else {
        printf("SCREEN_PROPERTY_KEYMAP: %s\n", keymap);
        if (keymap[0] == '/') {
            int error = access(keymap, R_OK) == 0 ? 0 : errno;
            printf("Keymap file readable: %s (%d)\n", error ? strerror(error) : "yes", error);
        }
    }

    screen_destroy_context(screen);
    return status == 0 ? EXIT_SUCCESS : EXIT_FAILURE;
}
