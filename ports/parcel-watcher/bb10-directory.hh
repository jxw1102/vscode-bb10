#ifndef PARCEL_WATCHER_BB10_DIRECTORY_H
#define PARCEL_WATCHER_BB10_DIRECTORY_H

#include <cstring>
#include <dirent.h>
#include <memory>
#include <string>

#include "bb10-inotify.h"

template <typename Error>
void readWatchDirectory(Watcher &watcher, const std::shared_ptr<DirTree> &tree,
                        const std::string &root, Error makeError) {
  struct stat attributes;
  if (lstat(root.c_str(), &attributes) == -1) {
    if (root != tree->root && (errno == ENOENT || errno == EACCES)) {
      return;
    }
    throw makeError(strerror(errno));
  }
  if (!S_ISDIR(attributes.st_mode)) {
    tree->add(root, watchMtime(attributes), false);
    return;
  }

  std::unique_ptr<DIR, decltype(&closedir)> dir(opendir(root.c_str()), closedir);
  if (!dir) {
    if (root != tree->root && (errno == ENOENT || errno == EACCES || errno == ENOTDIR)) {
      return;
    }
    throw makeError(strerror(errno));
  }
  tree->add(root, watchMtime(attributes), true);

  for (;;) {
    errno = 0;
    const auto *entry = readdir(dir.get());
    if (!entry) {
      if (errno != 0) {
        throw makeError(strerror(errno));
      }
      break;
    }
    if (!strcmp(entry->d_name, ".") || !strcmp(entry->d_name, "..")) {
      continue;
    }
    const std::string path = root + "/" + entry->d_name;
    if (!watcher.isIgnored(path)) {
      readWatchDirectory(watcher, tree, path, makeError);
    }
  }
}

#endif
