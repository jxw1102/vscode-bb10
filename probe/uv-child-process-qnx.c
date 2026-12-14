#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#include "uv.h"

static int child_main(const char *arg0, const char *cwd) {
  const char *fixture = getenv("BB10_SPAWN_PROBE");
  struct stat actual, expected;
  if (strcmp(arg0, "bb10-probe-argv0") != 0 ||
      !fixture || strcmp(fixture, "inherited") != 0 ||
      stat(".", &actual) != 0 || stat(cwd, &expected) != 0 ||
      actual.st_dev != expected.st_dev || actual.st_ino != expected.st_ino ||
      getsid(0) != getpid() || fcntl(3, F_GETFD) != -1)
    return 125;

  if (write(STDOUT_FILENO, "out\n", 4) != 4 || write(4, "ipc\n", 4) != 4)
    return 126;
  return 127;
}

static void on_exit(uv_process_t *child, int64_t status, int signal) {
  int *result = child->data;
  *result = signal == 0 ? (int)status : -signal;
  uv_close((uv_handle_t *)child, NULL);
}

static int run_child(uv_process_options_t *options, int *exit_status) {
  uv_loop_t loop;
  int error = uv_loop_init(&loop);
  if (error)
    return error;
  uv_process_t child;
  child.data = exit_status;
  error = uv_spawn(&loop, &child, options);
  if (error)
    uv_close((uv_handle_t *)&child, NULL);
  uv_run(&loop, UV_RUN_DEFAULT);
  const int close_error = uv_loop_close(&loop);
  return error ? error : close_error;
}

int main(int argc, char **argv) {
  if (argc == 3 && strcmp(argv[1], "--child") == 0)
    return child_main(argv[0], argv[2]);

  const char *home = getenv("HOME");
  const char *cwd = getenv("TMPDIR");
  if (!home || home[0] != '/' || !cwd || cwd[0] != '/' || chdir(home) != 0 ||
      !freopen("bb10-uv-child-process.log", "w", stdout) ||
      !freopen("bb10-uv-child-process-errors.log", "w", stderr))
    return 1;

  char executable[PATH_MAX];
  size_t path_len = sizeof(executable);
  if (uv_exepath(executable, &path_len) != 0)
    return 2;
  char *basename = strrchr(executable, '/');
  if (!basename)
    return 2;
  *basename++ = '\0';

  char search_path[PATH_MAX + sizeof("PATH=")];
  snprintf(search_path, sizeof(search_path), "PATH=%s", executable);
  char *child_env[] = {search_path, "BB10_SPAWN_PROBE=inherited", NULL};
  char *child_argv[] = {"bb10-probe-argv0", "--child", (char *)cwd, NULL};
  char output_path[] = "tmp/uv-child-process-XXXXXX";
  int output = mkstemp(output_path);
  if (output < 0)
    return 2;
  unlink(output_path);

  uv_stdio_container_t stdio[5] = {{0}};
  stdio[1].flags = stdio[4].flags = UV_INHERIT_FD;
  stdio[1].data.fd = stdio[4].data.fd = output;
  uv_process_options_t options = {
      .exit_cb = on_exit,
      .file = basename,
      .args = child_argv,
      .env = child_env,
      .cwd = cwd,
      .flags = UV_PROCESS_DETACHED,
      .stdio_count = 5,
      .stdio = stdio,
  };
  int status = -1;
  int error = run_child(&options, &status);
  char captured[8];
  const int success = lseek(output, 0, SEEK_SET) == 0 &&
                      read(output, captured, sizeof(captured)) == sizeof(captured) &&
                      memcmp(captured, "out\nipc\n", sizeof(captured)) == 0;
  close(output);
  if (error || status != 127 || !success) {
    fprintf(stderr, "Child launch failed (%d), exit status %d, output matched %d.\n",
            error, status, success);
    return 3;
  }

  options.stdio_count = 0;
  options.file = "bb10-probe-nonexistent-executable";
  error = run_child(&options, &status);
  if (error != UV_ENOENT) {
    fprintf(stderr, "Missing executable returned %d.\n", error);
    return 4;
  }
  options.file = basename;
  options.cwd = "";
  error = run_child(&options, &status);
  if (error != UV_ENOENT) {
    fprintf(stderr, "Empty working directory returned %d.\n", error);
    return 5;
  }

  puts("BB10_UV_CHILD_PROCESS_OK");
  return 0;
}
