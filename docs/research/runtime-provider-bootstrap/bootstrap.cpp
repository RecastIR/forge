#include <cstdio>
#include <stdexcept>
#include <string>

static int initialized;
struct Initializer {
    Initializer() { initialized = 7; }
    ~Initializer() { std::puts("cpp-finalize"); }
} initializer;

thread_local int local_value = 3;

int main(int argc, char **) {
    try {
        if (argc > 0) throw std::runtime_error(std::string("cpp-start"));
    } catch (const std::exception &error) {
        std::printf("%s:%d\n", error.what(), initialized + local_value);
    }
    return 0;
}
