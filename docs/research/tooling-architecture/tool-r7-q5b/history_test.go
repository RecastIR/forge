package q5b

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

type observation struct {
	MS      int64
	Methods [][]struct {
		Name     string
		Code, US int64
	}
}

func historical(p observation, limits [2]int64) obj {
	var producer, intervening, uses int64
	count := 0
	for _, method := range p.Methods {
		start := -1
		for i, c := range method {
			switch c.Name {
			case "forge lift", "executable_contract", "xcrun":
				if c.Code == 0 {
					start = i
				}
				continue
			case "guest program", "translated", "baseline.native", "baseline.o2.native":
			default:
				if !strings.HasPrefix(c.Name, "dynamic-tls-") {
					continue
				}
			}
			if start >= 0 {
				producer = add(producer, method[start].US)
				for _, other := range method[start+1 : i] {
					intervening = add(intervening, other.US)
				}
				uses = add(uses, c.US)
				count++
				start = -1
			}
		}
	}
	hard, target := units(limits[0], sec), units(limits[1], sec)
	elapsed := units(p.MS, 1_000_000)
	occupied := units(add(producer, intervening, uses), 1000)
	return obj{"elapsed": elapsed, "hard": hard - elapsed, "target": target - elapsed, "count": count,
		"parts_us": seq{producer, intervening, uses}, "protected": occupied,
		"proxy_slack": hard - units(uses, 1000), "protected_slack": hard - occupied}
}

func TestHistorical(t *testing.T) {
	var cfg struct {
		Phase   times               `json:"darwin_phase_s"`
		Targets map[string][2]int64 `json:"watchdog_target_seconds"`
	}
	read("limits.json", &cfg)
	var input struct {
		Profiles map[string]observation
		Steps    [][2]string
	}
	read(filepath.Join(os.Getenv("Q5_OUT"), "history.json"), &input)
	dev := historical(input.Profiles["console"], cfg.Targets["dev_console"])
	dev["two_companions"] = dev["protected_slack"].(int64) - 10*sec
	san := historical(input.Profiles["corrected"], cfg.Targets["sanitize_executable"])
	var cost, wall int64
	for _, step := range input.Steps {
		if step[1] == "prepare" {
			cost = add(cost, 120, 1)
		}
	}
	for _, n := range cfg.Phase {
		wall = add(wall, n)
	}
	emit("history.gz", func(send func(any)) {
		send(dev)
		send(san)
		left := cfg.Phase["preparation"] - cost
		send(seq{cost, left, wall - cfg.Phase["custody"] - left, wall - left})
	})
}
