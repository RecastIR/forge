/* Compile this file to LLVM IR for the resolved execution target. No executable
 * is run, and no build-machine sizeof/offsetof enters the observation. */
#include "forge/msvcrt_process.h"
#include "forge/process.h"

#define FORGE_NATIVE_CONTRACT_SYMBOL forge_probe_native_contract
#include "native_contract.h"
#undef FORGE_NATIVE_CONTRACT_SYMBOL

/* Tentative definitions retain the C declaration's field types. An explicit
 * zero aggregate initializer can make Clang synthesize padding fields in its
 * constant storage type, which is not the declared structure being checked. */
#define FORGE_NATIVE_FIELD(type, field)                                                            \
    offsetof(type, field), sizeof(((type *)0)->field), _Alignof(__typeof__(((type *)0)->field))
#define FORGE_NATIVE_LAYOUT(type, ...)                                                             \
    const uint64_t forge_native_layout_##type[] = {sizeof(type), _Alignof(type), __VA_ARGS__};     \
    const type forge_native_shape_##type;
#include "native_abi_fields.def"
#undef FORGE_NATIVE_LAYOUT
#undef FORGE_NATIVE_FIELD

/* Referencing the declared function forces Clang to retain its target ABI
 * declaration. Only names are listed here; signatures remain header-owned. */
#define FORGE_NATIVE_FUNCTION(name) __typeof__(&name) const forge_native_function_##name = &name
FORGE_NATIVE_FUNCTION(forge_rt_enter);
FORGE_NATIVE_FUNCTION(forge_rt_leave);
FORGE_NATIVE_FUNCTION(forge_rt_report_scalar_boundary);
FORGE_NATIVE_FUNCTION(forge_rt_resolve_process_scalar);
FORGE_NATIVE_FUNCTION(forge_rt_primary_teb);
FORGE_NATIVE_FUNCTION(forge_lifted_artifact);
FORGE_NATIVE_FUNCTION(forge_lifted_image);
FORGE_NATIVE_FUNCTION(forge_rt_get_std_handle);
FORGE_NATIVE_FUNCTION(forge_rt_write_file);
FORGE_NATIVE_FUNCTION(forge_rt_lstrlen_a);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_strlen);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_strchr);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_strcmp);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_stricmp);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_strncmp);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_memcpy);
FORGE_NATIVE_FUNCTION(forge_rt_set_last_error);
FORGE_NATIVE_FUNCTION(forge_rt_get_last_error);
FORGE_NATIVE_FUNCTION(forge_rt_sleep);
FORGE_NATIVE_FUNCTION(forge_rt_exit_process);
FORGE_NATIVE_FUNCTION(forge_rt_set_unhandled_exception_filter);
FORGE_NATIVE_FUNCTION(forge_rt_initialize_critical_section);
FORGE_NATIVE_FUNCTION(forge_rt_enter_critical_section);
FORGE_NATIVE_FUNCTION(forge_rt_leave_critical_section);
FORGE_NATIVE_FUNCTION(forge_rt_delete_critical_section);
FORGE_NATIVE_FUNCTION(forge_rt_tls_alloc);
FORGE_NATIVE_FUNCTION(forge_rt_tls_free);
FORGE_NATIVE_FUNCTION(forge_rt_tls_set_value);
FORGE_NATIVE_FUNCTION(forge_rt_tls_get_value);
FORGE_NATIVE_FUNCTION(forge_rt_virtual_protect);
FORGE_NATIVE_FUNCTION(forge_rt_virtual_query);
FORGE_NATIVE_FUNCTION(forge_rt_get_startup_info_a);
FORGE_NATIVE_FUNCTION(forge_rt_get_startup_info_w);
FORGE_NATIVE_FUNCTION(forge_rt_get_command_line_a);
FORGE_NATIVE_FUNCTION(forge_rt_get_command_line_w);
FORGE_NATIVE_FUNCTION(forge_rt_get_environment_variable_w);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_malloc);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_calloc);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_free);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_errno);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_iob_func);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_puts);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_vfprintf);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_fwrite);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_atoi);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_strtol);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_strtoul);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_getmainargs);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_setusermatherr);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_set_app_type);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_amsg_exit);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_initterm);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_onexit);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_cexit);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_exit);
FORGE_NATIVE_FUNCTION(forge_rt_msvcrt_abort);
#undef FORGE_NATIVE_FUNCTION

/* Descriptor versions and native binding offsets are observed from the public
 * declarations. The LLVM validator does not maintain numeric layout copies. */
#define FORGE_NATIVE_ARTIFACT(type, version)                                                       \
    const uint64_t forge_native_artifact_version_##type[] = {version}
FORGE_NATIVE_ARTIFACT(forge_rt_artifact, FORGE_RT_ARTIFACT_VERSION);
FORGE_NATIVE_ARTIFACT(forge_rt_named_artifact, FORGE_RT_NAMED_ARTIFACT_VERSION);
FORGE_NATIVE_ARTIFACT(forge_rt_crt_artifact, FORGE_RT_CRT_ARTIFACT_VERSION);
FORGE_NATIVE_ARTIFACT(forge_rt_function_import_artifact, FORGE_RT_FUNCTION_IMPORT_ARTIFACT_VERSION);
FORGE_NATIVE_ARTIFACT(forge_rt_pe_artifact, FORGE_RT_PE_ARTIFACT_VERSION);
FORGE_NATIVE_ARTIFACT(forge_rt_protection_artifact, FORGE_RT_PROTECTION_ARTIFACT_VERSION);
FORGE_NATIVE_ARTIFACT(forge_rt_query_header_artifact, FORGE_RT_QUERY_HEADER_ARTIFACT_VERSION);
FORGE_NATIVE_ARTIFACT(forge_rt_loader_pages_artifact, FORGE_RT_LOADER_PAGES_ARTIFACT_VERSION);
#undef FORGE_NATIVE_ARTIFACT

const uint64_t forge_native_artifact_binding_offsets[] = {offsetof(forge_rt_artifact, version),
                                                          offsetof(forge_rt_artifact, entry)};
const uint64_t forge_native_image_binding_offsets[] = {offsetof(forge_rt_image, regions),
                                                       offsetof(forge_rt_image, count)};

/* The actual C calls identify which native argument carries each callback.
 * Loading a declared function-pointer object keeps that role visible at -O0
 * without copying a parameter index or a native function signature. */
extern forge_rt_initializer_dispatch forge_probe_initializer_binding;
extern forge_rt_termination_dispatch forge_probe_termination_binding;
extern const forge_rt_image *forge_probe_image_binding;

void forge_probe_bind_image(void) { (void)forge_rt_enter(0, 0, forge_probe_image_binding, 0, 0); }

void forge_probe_bind_initializer(void) {
    (void)forge_rt_msvcrt_initterm(0, 0, 0, 0, 0, forge_probe_initializer_binding);
}

void forge_probe_bind_cexit(void) {
    (void)forge_rt_msvcrt_cexit(0, 0, forge_probe_termination_binding);
}

void forge_probe_bind_exit(void) {
    (void)forge_rt_msvcrt_exit(0, 0, 0, forge_probe_termination_binding);
}

/* Indirect calls preserve the callback function type even with opaque LLVM
 * pointers. The function-pointer declarations still come from the runtime ABI. */
void forge_probe_call_entry(const forge_rt_artifact *artifact, forge_rt_execution *execution) {
    artifact->entry(execution);
}

void forge_probe_call_initializer(forge_rt_initializer_dispatch dispatch,
                                  forge_rt_execution *execution, uint64_t address) {
    dispatch(execution, address);
}

void forge_probe_call_termination(forge_rt_termination_dispatch dispatch,
                                  forge_rt_execution *execution, uint64_t site, uint64_t target) {
    dispatch(execution, site, target);
}
