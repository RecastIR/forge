/* RTP.1: no platform headers, no execution, no guest-pointer forwarding. */
struct record {
    long number;
    __WCHAR_TYPE__ character;
    void *address;
};

const unsigned long long layout[] = {
    sizeof(long), sizeof(__WCHAR_TYPE__), sizeof(void *), sizeof(long double),
    __builtin_offsetof(struct record, address), sizeof(struct record),
    sizeof(__builtin_va_list)
};

long read_number(const struct record *input) {
    return input->number;
}

void *read_address(const struct record *input) {
    return input->address;
}

long variadic_long(int count, ...) {
    __builtin_va_list arguments;
    __builtin_va_start(arguments, count);
    long result = __builtin_va_arg(arguments, long);
    __builtin_va_end(arguments);
    return result;
}
