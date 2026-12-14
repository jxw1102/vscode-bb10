#ifndef PARCEL_WATCHER_BB10_INOTIFY_H
#define PARCEL_WATCHER_BB10_INOTIFY_H

#include <cerrno>
#include <cstdint>
#include <fcntl.h>
#include <sys/inotify.h>
#include <sys/stat.h>
#include <unistd.h>

inline bool configureWatchFd(int fd) {
  const int status = fcntl(fd, F_GETFL);
  return status != -1 && fcntl(fd, F_SETFL, status | O_NONBLOCK) != -1 &&
         fcntl(fd, F_SETFD, FD_CLOEXEC) != -1;
}

inline int openWatchPipe(int (&fds)[2]) {
  if (pipe(fds) == -1) {
    return -1;
  }
  if (configureWatchFd(fds[0]) && configureWatchFd(fds[1])) {
    return 0;
  }
  const int error = errno;
  close(fds[0]);
  close(fds[1]);
  errno = error;
  return -1;
}

inline int openInotify() {
  const int fd = inotify_init();
  if (fd == -1 || configureWatchFd(fd)) {
    return fd;
  }
  const int error = errno;
  close(fd);
  errno = error;
  return -1;
}

inline uint64_t watchMtime(const struct stat &entry) {
  return static_cast<uint64_t>(entry.st_mtime) * 1000000000;
}

#endif
