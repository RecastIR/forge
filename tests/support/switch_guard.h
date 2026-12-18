#pragma once

#include "lift/cfg.h"

#include <iterator>
#include <optional>

namespace forge::test {
    // Read the actual partitioned edges. Decoding JA alone cannot establish
    // that its default and in-range paths survived graph construction.
    inline std::optional<uint32_t> switchDefault(const x86::ControlFlowGraph &graph,
                                                 uint32_t guardRva) {
        const auto after = graph.upper_bound(guardRva);
        if (after == graph.begin()) {
            return {};
        }

        const auto &block = std::prev(after)->second;
        if (block.steps.empty() || block.exit != x86::Flow::Conditional) {
            return {};
        }

        const auto &guard = block.steps.back();
        const auto &edges = block.successors;
        if (guard.rva != guardRva || guard.flow != x86::Flow::Conditional || !guard.admitsTaken() ||
            !guard.admitsFallthrough() || edges.size() != 2 || edges[0] != guard.relativeTarget() ||
            edges[1] != guard.next || !graph.contains(edges[0]) || !graph.contains(edges[1])) {
            return {};
        }

        return edges[0];
    }
} // namespace forge::test
