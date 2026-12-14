#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static int executable_path(char *path, size_t capacity, const char *argv0) {
  int fd = open("/proc/self/exefile", O_RDONLY);
  if (fd >= 0) {
    ssize_t size = read(fd, path, capacity - 1);
    close(fd);
    if (size > 0 && (size_t)size < capacity - 1) {
      path[size] = '\0';
      path[strcspn(path, "\r\n")] = '\0';
      return 0;
    }
  }
  if (strchr(argv0, '/') == NULL || strlen(argv0) >= capacity)
    return -1;
  strcpy(path, argv0);
  return 0;
}

int main(int argc, char **argv) {
  char self[PATH_MAX];
  char git[PATH_MAX];
  char script[PATH_MAX];
  const char exec_suffix[] = "/libexec/git-core";

  if (executable_path(self, sizeof(self), argv[0]) != 0) {
    fputs("Unable to resolve the Git command path.\n", stderr);
    return EXIT_FAILURE;
  }
  char *base = strrchr(self, '/');
  if (base == NULL)
    return EXIT_FAILURE;
  *base++ = '\0';

  size_t directory_length = strlen(self);
  size_t suffix_length = sizeof(exec_suffix) - 1;
  const char *relative_git =
      directory_length >= suffix_length &&
      strcmp(self + directory_length - suffix_length, exec_suffix) == 0
      ? "../../bin/git" : "git";
  int length = snprintf(git, sizeof(git), "%s/%s", self, relative_git);
  if (length < 0 || (size_t)length >= sizeof(git))
    return EXIT_FAILURE;

  int first = 1;
  char **args = calloc((size_t)argc + 2, sizeof(*args));
  if (args == NULL)
    return EXIT_FAILURE;
  length = snprintf(script, sizeof(script), "%s/shell/%s", self, base);
  if (length >= 0 && (size_t)length < sizeof(script) && access(script, R_OK) == 0) {
    args[0] = "/bin/sh";
    args[first++] = script;
  } else {
    args[0] = git;
    if (strncmp(base, "git-", 4) == 0)
      args[first++] = base + 4;
  }
  memcpy(args + first, argv + 1, (size_t)argc * sizeof(*args));
  execv(args[0], args);
  perror("Launch bundled Git");
  free(args);
  return EXIT_FAILURE;
}
