/* SDK-free archive mechanism fixtures use the same record expressions. Only
 * the inventory's observation owner emits the archive-level ABI record. These
 * fixture bodies are not evidence that production implementation CUs execute. */
#ifdef FORGE_NATIVE_CONTRACT_SYMBOL
#include "native_contract.h"
#else
__attribute__((used)) static int forge_archive_fixture(void) { return 7; }
#endif
