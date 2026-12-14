#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <limits.h>
#include <signal.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <unistd.h>

static bool same_directory(const struct stat *first, const struct stat *second) {
  return S_ISDIR(second->st_mode) && first->st_dev == second->st_dev &&
         first->st_ino == second->st_ino;
}

static bool remove_entry(const char *path, int parent_fd);

static bool empty_directory(int fd, const struct stat *expected) {
  struct stat current;
  if (fchdir(fd) != 0 || stat(".", &current) != 0 ||
      !same_directory(expected, &current))
    return false;

  DIR *directory = opendir(".");
  if (!directory)
    return false;

  bool success = true;
  for (;;) {
    errno = 0;
    struct dirent *entry = readdir(directory);
    if (!entry) {
      success = errno == 0;
      break;
    }
    if (strcmp(entry->d_name, ".") == 0 || strcmp(entry->d_name, "..") == 0)
      continue;
    if (!remove_entry(entry->d_name, fd)) {
      success = false;
      break;
    }
  }
  if (closedir(directory) != 0)
    success = false;
  return success;
}

static bool remove_entry(const char *path, int parent_fd) {
  struct stat expected;
  if (lstat(path, &expected) != 0)
    return errno == ENOENT;
  if (!S_ISDIR(expected.st_mode))
    return unlink(path) == 0 || errno == ENOENT;

  int fd = open(path, O_RDONLY | O_NONBLOCK | O_NOFOLLOW | O_CLOEXEC);
  if (fd < 0)
    return errno == ENOENT;
  struct stat opened;
  bool success = fstat(fd, &opened) == 0 &&
                 same_directory(&expected, &opened) &&
                 empty_directory(fd, &expected);
  close(fd);
  if (fchdir(parent_fd) != 0 || !success)
    return false;
  struct stat remaining;
  if (lstat(path, &remaining) != 0)
    return errno == ENOENT;
  return same_directory(&expected, &remaining) &&
         (rmdir(path) == 0 || errno == ENOENT);
}

static int delete_tree(const char *path) {
  const char *name = strrchr(path, '/');
  name = name ? name + 1 : path;
  if (!*name || strcmp(name, ".") == 0 || strcmp(name, "..") == 0)
    return EXIT_FAILURE;

  int parent = open(".", O_RDONLY | O_CLOEXEC);
  if (parent < 0)
    return EXIT_FAILURE;
  const bool success = remove_entry(path, parent);
  close(parent);
  return success ? EXIT_SUCCESS : EXIT_FAILURE;
}

static int report_exec_error(int fd) {
  const int error = errno;
  ssize_t written;
  do {
    written = write(fd, &error, sizeof(error));
  } while (written < 0 && errno == EINTR);
  return 127;
}

static int exec_uv_child(char **argv) {
  char *end;
  const long parsed_fd = strtol(argv[2], &end, 10);
  if (end == argv[2] || *end != '\0' || parsed_fd < 3 || parsed_fd >= INT_MAX)
    return 127;
  const int error_fd = (int)parsed_fd;
  if (fcntl(error_fd, F_SETFD, FD_CLOEXEC) < 0)
    return report_exec_error(error_fd);

  for (int fd = 0; fd < 3; ++fd) {
    int flags = fcntl(fd, F_GETFL);
    if (flags >= 0 && (flags & O_NONBLOCK))
      fcntl(fd, F_SETFL, flags & ~O_NONBLOCK);
  }

  if (argv[3][0] == '1' && chdir(argv[4]) != 0)
    return report_exec_error(error_fd);

  if (argv[5][0] || argv[6][0])
    setgroups(0, NULL);
  if (argv[6][0] && setgid((gid_t)strtoul(argv[6], NULL, 10)) != 0)
    return report_exec_error(error_fd);
  if (argv[5][0] && setuid((uid_t)strtoul(argv[5], NULL, 10)) != 0)
    return report_exec_error(error_fd);

  execvp(argv[7], &argv[8]);
  return report_exec_error(error_fd);
}

static int exec_pty_child(char **argv) {
  const int error_fd = STDERR_FILENO + 1;
  if (fcntl(error_fd, F_SETFD, FD_CLOEXEC) < 0)
    return report_exec_error(error_fd);

  sigset_t blocked, previous;
  sigemptyset(&blocked);
  sigaddset(&blocked, SIGTTOU);
  if (ioctl(STDIN_FILENO, TIOCSCTTY, 0) < 0 ||
      sigprocmask(SIG_BLOCK, &blocked, &previous) < 0 ||
      tcsetpgrp(STDIN_FILENO, getpgrp()) < 0 ||
      sigprocmask(SIG_SETMASK, &previous, NULL) < 0)
    return report_exec_error(error_fd);
  if (argv[2][0] && chdir(argv[2]) != 0)
    return report_exec_error(error_fd);
  if (argv[3][0] && argv[4][0] &&
      (setgid((gid_t)strtoul(argv[4], NULL, 10)) != 0 ||
       setuid((uid_t)strtoul(argv[3], NULL, 10)) != 0))
    return report_exec_error(error_fd);
  execvp(argv[5], &argv[5]);
  return report_exec_error(error_fd);
}

int main(int argc, char **argv) {
  if (argc == 3 && strcmp(argv[1], "--delete-tree") == 0)
    return delete_tree(argv[2]);
  if (argc >= 9 && strcmp(argv[1], "--uv-spawn") == 0)
    return exec_uv_child(argv);
  if (argc >= 6 && strcmp(argv[1], "--pty-spawn") == 0)
    return exec_pty_child(argv);

  if (argc < 4) {
    fputs("Expected working directory, executable, and child argument vector.\n",
          stderr);
    return EXIT_FAILURE;
  }
  if (chdir(argv[1]) != 0) {
    perror("Change child working directory");
    return 127;
  }
  execvp(argv[2], &argv[3]);
  const int error = errno;
  perror("Start child executable");
  return error == ENOENT ? 127 : 126;
}
