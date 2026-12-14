#include <dlfcn.h>

/* ARM EHABI does not export the generic libunwind symbol lookup entry point. */
void *_Unwind_FindEnclosingFunction(void *address) {
    Dl_info symbol;
    if (dladdr(address, &symbol) && symbol.dli_saddr != 0)
        return symbol.dli_saddr;
    return address;
}
