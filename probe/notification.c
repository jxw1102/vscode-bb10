#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#include <bps/bps.h>
#include <bps/notification.h>

int main(void) {
  const char *home = getenv("HOME");
  if (!home || home[0] != '/' || chdir(home) != 0 ||
      !freopen("bb10-notification.log", "w", stdout)) {
    return 1;
  }
  if (bps_initialize() != BPS_SUCCESS) {
    puts("Could not initialize BlackBerry Platform Services.");
    return 1;
  }

  char id[80];
  snprintf(id, sizeof(id), "code_oss_probe_%ld_%ld", (long)getpid(),
           (long)time(NULL));
  int result = 1;
  notification_message_t *message = NULL;
  if (notification_request_events(0) != BPS_SUCCESS ||
      notification_message_create(&message) != BPS_SUCCESS ||
      notification_message_set_item_id(message, id) != BPS_SUCCESS ||
      notification_message_set_request_id(message, id) != BPS_SUCCESS ||
      notification_message_set_title(message, "Code OSS BlackBerry probe") != BPS_SUCCESS ||
      notification_message_set_subtitle(message, "Local notification test") != BPS_SUCCESS ||
      notification_notify(message) != BPS_SUCCESS) {
    puts("Could not submit the BlackBerry notification.");
  } else {
    bps_event_t *event = NULL;
    if (bps_get_event(&event, 5000) == BPS_SUCCESS && event &&
        bps_event_get_domain(event) == notification_get_domain()) {
      const char *reply_id = notification_event_get_request_id(event);
      if (reply_id && strcmp(reply_id, id) == 0 &&
          notification_event_get_response(event) == NOTIFICATION_OK) {
        puts("BB10_NOTIFICATION_SERVICE_OK");
        result = 0;
      } else {
        puts("The notification service rejected the request.");
      }
    } else {
      puts("No response from the notification service.");
    }
  }
  if (message)
    notification_message_destroy(&message);
  bps_shutdown();
  return result;
}
