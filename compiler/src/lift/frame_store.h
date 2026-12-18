#pragma once

#include "lift/local_call.h"

#include <set>

namespace forge::x86 {
    // One synchronous proof sees a fixed snapshot of the staging graphs. Only a
    // demand for a frame address populates these maps.
    class FrameStores {
      public:
        enum class Use : uint8_t { ImageDisjointness, SavedImport };

        FrameStores(const CallInputAnalysis &inputs, CallerCFG graph,
                    const llvm::MCInstrInfo &instructions, const InstructionOperands &operands,
                    Use use = Use::ImageDisjointness)
            : inputs(inputs), graph(graph), instructions(instructions), operands(operands),
              use(use) {}

        std::optional<llvm::StringRef> check(uint32_t function, const Step &store, unsigned bytes);

        // A saved value must be in the current allocation, below the live return
        // slot. Being somewhere in checked stack storage is insufficient.
        int64_t savedOffset(uint32_t function, const Step &call, const Step &store,
                            int64_t displacement);

      private:
        struct ReturnSearch;
        struct Slice;

        struct Base {
            uint32_t definition;
            int64_t offset;

            bool operator==(const Base &) const = default;
        };

        struct Frame {
            // Offsets from this activation's entry RSP. A SUB can move RSP below
            // the proven lower bound. Only a successful stack check extends it.
            int64_t rsp, floor;
            std::optional<Base> rbp;
        };

        const CallInputAnalysis &inputs;
        CallerCFG graph;
        const llvm::MCInstrInfo &instructions;
        const InstructionOperands &operands;
        Use use;
        std::map<uint32_t, std::map<uint32_t, Frame>> frames;
        std::set<uint32_t> returns;

        static constexpr unsigned maxPositions = 1024;
        static constexpr unsigned maxEdges = 4096;
        unsigned positions = 0;
        unsigned edges = 0;

        std::optional<uint32_t> directCallee(uint32_t function, const Step &step) const;
        bool reachesReturn(uint32_t target);
        std::optional<Frame> entryFrame(uint32_t function);
        bool resume(uint32_t function, const Step &step, Frame &frame);
        bool transfer(uint32_t function, const Step &step, Frame &frame);
        bool registerWrite(const Step &step, Frame &frame) const;
        bool solve(uint32_t function, const Step &store);
    };
} // namespace forge::x86
