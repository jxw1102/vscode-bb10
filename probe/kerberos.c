#include <gssapi/gssapi.h>
#include <krb5.h>
#include <stdio.h>
#include <stdlib.h>

int main(void) {
  krb5_context context;
  krb5_error_code error = krb5_init_context(&context);
  if (error != 0) {
    fprintf(stderr, "krb5_init_context: %ld\n", (long)error);
    return EXIT_FAILURE;
  }
  krb5_free_context(context);

  char service[] = "HTTP@localhost";
  gss_buffer_desc input = {sizeof(service) - 1, service};
  gss_name_t name = GSS_C_NO_NAME;
  OM_uint32 minor;
  OM_uint32 major = gss_import_name(&minor, &input, GSS_C_NT_HOSTBASED_SERVICE, &name);
  if (major != GSS_S_COMPLETE) {
    fprintf(stderr, "gss_import_name: %lu / %lu\n",
            (unsigned long)major, (unsigned long)minor);
    return EXIT_FAILURE;
  }

  gss_OID_set mechanisms = GSS_C_NO_OID_SET;
  major = gss_indicate_mechs(&minor, &mechanisms);
  if (major != GSS_S_COMPLETE || !mechanisms || mechanisms->count == 0) {
    fprintf(stderr, "gss_indicate_mechs: %lu / %lu\n",
            (unsigned long)major, (unsigned long)minor);
    gss_release_name(&minor, &name);
    return EXIT_FAILURE;
  }

  gss_release_oid_set(&minor, &mechanisms);
  gss_release_name(&minor, &name);
  puts("BB10_GSSAPI_OK");
  return EXIT_SUCCESS;
}
