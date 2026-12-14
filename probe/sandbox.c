#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <spawn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/procmgr.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

enum { kFixtureFd = 3, kFdCount = 4 };

static void report(const char *test, int error) {
  printf("%s %s (%d)\n", test, error ? strerror(error) : "OK", error);
  fflush(stdout);
}

static int child_status(pid_t pid) {
  if (pid < 0)
    return errno;
  int status;
  pid_t result;
  do {
    result = waitpid(pid, &status, 0);
  } while (result < 0 && errno == EINTR);
  if (result < 0)
    return errno;
  if (!WIFEXITED(status) || WEXITSTATUS(status) != 0)
    return EIO;
  return 0;
}

static int map_and_spawn(char *exe, char *const args[], int fixture) {
  const int descriptors[kFdCount] = {SPAWN_FDCLOSED, STDOUT_FILENO,
                                    STDERR_FILENO, fixture};
  struct inheritance inherit = {0};
  return child_status(spawn(exe, kFdCount, descriptors, &inherit, args, NULL));
}

static int try_open(const char *path) {
  int fd = open(path, O_RDONLY);
  if (fd < 0)
    return errno;
  close(fd);
  return 0;
}

static void try_fork(const char *label) {
  pid_t child = fork();
  if (child == 0)
    _exit(0);
  report(label, child_status(child));
}

static void try_socket(const char *label) {
  int fd = socket(AF_INET, SOCK_STREAM, 0);
  int error = fd < 0 ? errno : 0;
  if (fd >= 0)
    close(fd);
  report(label, error);
}

static void run_child(char *exe, const char *root, const char *fixture) {
  char *leaf[] = {exe, "--leaf", NULL};
  report("baseline spawn", map_and_spawn(exe, leaf, SPAWN_FDCLOSED));
  try_fork("baseline fork");
  report("baseline fixture path", try_open(fixture));
  try_socket("baseline IPv4 socket");

  const unsigned deny = PROCMGR_ADN_ROOT | PROCMGR_ADN_NONROOT |
                        PROCMGR_AOP_DENY | PROCMGR_AOP_LOCK;
  report("lock spawn ability",
         procmgr_ability(0, deny | PROCMGR_AID_SPAWN, PROCMGR_AID_EOL));
  report("lock fork ability",
         procmgr_ability(0, deny | PROCMGR_AID_FORK, PROCMGR_AID_EOL));
  report("restricted spawn", map_and_spawn(exe, leaf, SPAWN_FDCLOSED));
  try_fork("restricted fork");

  int root_error = chroot(root) < 0 ? errno : 0;
  report("change root", root_error);
  if (!root_error) {
    int cwd_error = chdir("/") < 0 ? errno : 0;
    report("set working directory inside root", cwd_error);
    if (!cwd_error)
      report("fixture path after changing root", try_open(fixture));
    try_socket("IPv4 socket after changing root");
  }

  char byte;
  ssize_t size = read(kFixtureFd, &byte, 1);
  report("read fixture descriptor passed at spawn",
         size < 0 ? errno : (size == 1 && byte == 'b' ? 0 : EIO));
}

static int read_executable(char *path, size_t capacity) {
  int fd = open("/proc/self/exefile", O_RDONLY);
  if (fd < 0)
    return -1;
  ssize_t length = read(fd, path, capacity - 1);
  int error = errno;
  close(fd);
  if (length <= 0 || (size_t)length == capacity - 1) {
    errno = length < 0 ? error : ENAMETOOLONG;
    return -1;
  }
  path[length] = '\0';
  path[strcspn(path, "\r\n")] = '\0';
  return 0;
}

int main(int argc, char **argv) {
  if (argc == 2 && strcmp(argv[1], "--leaf") == 0)
    return EXIT_SUCCESS;
  if (argc == 4 && strcmp(argv[1], "--child") == 0) {
    run_child(argv[0], argv[2], argv[3]);
    return EXIT_SUCCESS;
  }

  const char *home = getenv("HOME");
  if (!home || home[0] != '/') {
    fputs("Expected an absolute app HOME.\n", stderr);
    return EXIT_FAILURE;
  }
  if (chdir(home) != 0) {
    perror("Open app HOME");
    return EXIT_FAILURE;
  }
  if (!freopen("bb10-sandbox-probe.log", "w", stdout)) {
    perror("Open probe log");
    return EXIT_FAILURE;
  }
  char exe[PATH_MAX];
  if (read_executable(exe, sizeof(exe)) != 0) {
    report("resolve probe executable", errno);
    return EXIT_FAILURE;
  }

  char directory[] = "bb10-sandbox-XXXXXX";
  if (!mkdtemp(directory)) {
    report("create temporary directory", errno);
    return EXIT_FAILURE;
  }
  char root[PATH_MAX];
  char fixture[PATH_MAX];
  int root_size = snprintf(root, sizeof(root), "%s/%s/root", home, directory);
  int fixture_size =
      snprintf(fixture, sizeof(fixture), "%s/%s/fixture", home, directory);
  int result = EXIT_FAILURE;
  if (root_size < 0 || (size_t)root_size >= sizeof(root) ||
      fixture_size < 0 || (size_t)fixture_size >= sizeof(fixture)) {
    report("construct temporary paths", ENAMETOOLONG);
    goto cleanup_directory;
  }
  if (mkdir(root, 0700) != 0) {
    report("create probe root", errno);
    goto cleanup_directory;
  }
  int fd = open(fixture, O_RDWR | O_CREAT | O_EXCL, 0600);
  if (fd < 0) {
    report("create fixture", errno);
  } else {
    if (write(fd, "b", 1) == 1 && lseek(fd, 0, SEEK_SET) == 0) {
      char *child[] = {exe, "--child", root, fixture, NULL};
      int child_error = map_and_spawn(exe, child, fd);
      report("probe child exit", child_error);
      result = child_error ? EXIT_FAILURE : EXIT_SUCCESS;
    } else {
      report("prepare fixture", errno);
    }
    close(fd);
    unlink(fixture);
  }
  rmdir(root);
cleanup_directory:
  rmdir(directory);
  return result;
}
