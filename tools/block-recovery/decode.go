package main

import (
	"encoding/binary"
	"fmt"
	"math"
)

// decoded contains only structural facts for the explicitly enumerated bytes.
// There is no general x86 decoder and no inferred length for an unknown form.
type decoded struct {
	size        uint64
	mnemonic    string
	flow        string
	target      *uint64
	unsupported bool
}

func relativeTarget(next uint64, displacement int64) (*uint64, error) {
	if displacement < 0 {
		magnitude := uint64(-(displacement + 1)) + 1
		if next < magnitude {
			return nil, fmt.Errorf("relative target underflows the RVA domain")
		}
		value := next - magnitude
		return &value, nil
	}
	if uint64(displacement) > math.MaxUint64-next {
		return nil, fmt.Errorf("relative target overflows the RVA domain")
	}
	value := next + uint64(displacement)
	return &value, nil
}

func decode(bytes []byte, rva uint64) (decoded, error) {
	if len(bytes) == 0 {
		return decoded{}, fmt.Errorf("no bytes at requested instruction")
	}
	item := decoded{flow: "sequential"}
	var displacement int64
	var relative bool
	switch {
	case bytes[0] == 0x90:
		item.size, item.mnemonic = 1, "nop"
	case bytes[0] == 0xc3:
		item.size, item.mnemonic, item.flow = 1, "ret", "return"
	case bytes[0] == 0xcc:
		item.size, item.mnemonic, item.flow = 1, "int3", "terminal"
	case bytes[0] == 0xb8:
		item.size, item.mnemonic = 5, "mov"
	case bytes[0] == 0xeb:
		item.size, item.mnemonic, item.flow = 2, "jmp", "direct-jump"
		relative = true
	case bytes[0] == 0xe9:
		item.size, item.mnemonic, item.flow = 5, "jmp", "direct-jump"
		relative = true
	case bytes[0] == 0xe8:
		item.size, item.mnemonic, item.flow = 5, "call", "direct-call"
		relative = true
	case bytes[0] >= 0x70 && bytes[0] <= 0x7f:
		item.size, item.mnemonic, item.flow = 2, conditionNames[bytes[0]&15], "conditional"
		relative = true
	case len(bytes) >= 2 && bytes[0] == 0x0f && bytes[1] >= 0x80 && bytes[1] <= 0x8f:
		item.size, item.mnemonic, item.flow = 6, conditionNames[bytes[1]&15], "conditional"
		relative = true
	case len(bytes) >= 2 && bytes[0] == 0xff && bytes[1] == 0xe0:
		item.size, item.mnemonic, item.flow = 2, "jmp", "indirect-jump"
	case len(bytes) >= 2 && bytes[0] == 0xff && bytes[1] == 0xd0:
		item.size, item.mnemonic, item.flow = 2, "call", "indirect-call"
	case len(bytes) >= 2 && bytes[0] == 0x0f && bytes[1] == 0xa2:
		item.size, item.mnemonic, item.unsupported = 2, "cpuid", true
	case len(bytes) >= 2 && bytes[0] == 0x0f && bytes[1] == 0x0b:
		item.size, item.mnemonic, item.flow = 2, "ud2", "terminal"
	default:
		return decoded{}, fmt.Errorf("form is outside the bounded decoder at byte %#02x", bytes[0])
	}
	if uint64(len(bytes)) < item.size {
		return decoded{}, fmt.Errorf("truncated %s: need %d bytes, have %d", item.mnemonic, item.size, len(bytes))
	}
	if item.size > math.MaxUint64-rva {
		return decoded{}, fmt.Errorf("instruction extent overflows the RVA domain")
	}
	if relative {
		if item.size == 2 {
			displacement = int64(int8(bytes[1]))
		} else {
			displacement = int64(int32(binary.LittleEndian.Uint32(bytes[item.size-4 : item.size])))
		}
		var err error
		item.target, err = relativeTarget(rva+item.size, displacement)
		if err != nil {
			return decoded{}, err
		}
	}
	return item, nil
}

var conditionNames = [16]string{
	"jo", "jno", "jb", "jae", "je", "jne", "jbe", "ja",
	"js", "jns", "jp", "jnp", "jl", "jge", "jle", "jg",
}
