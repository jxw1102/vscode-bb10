#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/credential_client.h>
#include <sys/credential_pwd.h>
#include <unistd.h>

static int report(const char *operation, int status) {
    printf("%s %d\n", operation, status);
    fflush(stdout);
    return status;
}

int main(void) {
    const char *home = getenv("HOME");
    if (!home || home[0] != '/' || chdir(home) != 0 ||
        !freopen("bb10-credential-store.log", "w", stdout)) {
        fputs("Unable to open the credential probe log in app HOME.\n", stderr);
        return EXIT_FAILURE;
    }

    if (report("initialize", credential_client_initialize(
                                 CREDENTIAL_LOG_TARGET_SLOG2_CREATE_BUFFER)))
        return EXIT_FAILURE;
    if (!credential_client_is_available()) {
        puts("Credential Manager unavailable");
        return EXIT_FAILURE;
    }

    static const char fixture[] = "BB10 credential probe fixture";
    credential_t *record = NULL;
    credential_t *restored = NULL;
    char *handle = NULL;
    char *password = NULL;
    int status = report("create application credential",
                        credential_pwd_create("Electron BB10 probe", "fixture", fixture,
                                              CREDENTIAL_OWNER_TYPE_APPLICATION,
                                              CREDENTIAL_STORE_DEFAULT, &record));
    if (status)
        return EXIT_FAILURE;

    status = report("serialize credential handle",
                    credential_to_handle_string(record, &handle));
    if (!status)
        status = report("restore credential handle",
                        credential_from_handle_string(handle, &restored));
    if (!status)
        status = report("read credential", credential_pwd_get_password(restored, &password));
    if (!status)
        status = report("compare returned fixture", !password || strcmp(fixture, password) != 0);

    if (restored)
        credential_release(&restored);
    if (password)
        credential_util_free(password);
    if (handle)
        credential_util_free(handle);
    int delete_status = report("delete test credential", credential_delete(record));
    credential_release(&record);
    if (status || delete_status)
        return EXIT_FAILURE;

    puts("BB10_CREDENTIAL_STORE_OK");
    return EXIT_SUCCESS;
}
