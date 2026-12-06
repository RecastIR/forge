#ifndef FORGE_TESTS_REGION_CACHE_JSON_LINE_H
#define FORGE_TESTS_REGION_CACHE_JSON_LINE_H

#include <cstdint>
#include <cstdio>
#include <span>
#include <string>
#include <string_view>

namespace forge::research {
    // One machine-readable record per output line. Keys and string values are identifiers
    // and short diagnostics chosen by the harness. Quotes and backslashes are escaped.
    class JsonLine {
      public:
        // Distinct names avoid overload ambiguity between size_t, uint64_t, bool and double.
        JsonLine &string(std::string_view key, std::string_view value) {
            this->key(key);
            quote(value);
            return *this;
        }

        JsonLine &count(std::string_view key, uint64_t value) {
            this->key(key);
            text += std::to_string(value);
            return *this;
        }

        JsonLine &flag(std::string_view key, bool value) {
            this->key(key);
            text += value ? "true" : "false";
            return *this;
        }

        JsonLine &real(std::string_view key, double value) {
            this->key(key);
            appendDouble(value);
            return *this;
        }

        JsonLine &array(std::string_view key, std::span<const double> values) {
            this->key(key);
            text += '[';

            for (size_t i = 0; i < values.size(); ++i) {
                if (i != 0) {
                    text += ',';
                }

                appendDouble(values[i]);
            }

            text += ']';
            return *this;
        }

        void emit() {
            text += '}';
            std::puts(text.c_str());
            std::fflush(stdout);
        }

      private:
        void key(std::string_view name) {
            text += text.size() == 1 ? "" : ",";
            quote(name);
            text += ':';
        }

        void quote(std::string_view value) {
            text += '"';

            for (const char c : value) {
                if (c == '"' || c == '\\') {
                    text += '\\';
                }

                text += c;
            }

            text += '"';
        }

        void appendDouble(double value) {
            char buffer[32];
            std::snprintf(buffer, sizeof(buffer), "%.4f", value);
            text += buffer;
        }

        std::string text = "{";
    };
} // namespace forge::research

#endif
