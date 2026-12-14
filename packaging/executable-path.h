#ifndef BB10_EXECUTABLE_PATH_H_
#define BB10_EXECUTABLE_PATH_H_

#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

static int read_executable(char *path, size_t size) {
  int fd = open("/proc/self/exefile", O_RDONLY | O_CLOEXEC);
  if (fd < 0)
    return -1;

  ssize_t length;
  do {
    length = read(fd, path, size - 1);
  } while (length < 0 && errno == EINTR);
  int saved_errno = errno;
  close(fd);
  if (length <= 0 || (size_t)length == size - 1) {
    errno = length < 0 ? saved_errno : ENAMETOOLONG;
    return -1;
  }
  path[length] = '\0';
  path[strcspn(path, "\r\n")] = '\0';
  return 0;
}

static int join_path(char *dest, size_t size, const char *dir, const char *name) {
  int length = snprintf(dest, size, "%s/%s", dir, name);
  if (length < 0 || (size_t)length >= size) {
    errno = ENAMETOOLONG;
    return -1;
  }
  return 0;
}

#endif
