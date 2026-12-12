// SHV.0 descriptive ledger for the frozen archive set. Run from the repository root.
// This reads trusted repository receipts offline. It admits no qualification evidence.
package main

import (
	"archive/tar"
	"encoding/json"
	"encoding/xml"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path"
	"regexp"
	"strings"
	"time"
)

type interval struct {
	Name      string
	Started   time.Time `json:"started_at"`
	Completed time.Time `json:"completed_at"`
}

func (i interval) seconds() int { return int(i.Completed.Sub(i.Started) / time.Second) }

type job struct {
	interval
	ID         int64
	Run        int64 `json:"run_id"`
	Attempt    int   `json:"run_attempt"`
	Runner     int64 `json:"runner_id"`
	Labels     []string
	Conclusion string
	Created    time.Time `json:"created_at"`
	Steps      []interval
}

type suite struct {
	Tests []struct {
		Name    string  `xml:"name,attr"`
		Seconds float64 `xml:"time,attr"`
	} `xml:"testcase"`
}

func check(e error) {
	if e != nil {
		panic(e)
	}
}

var setup = regexp.MustCompile(`##\[end-action id=native\.__self;outcome=success;conclusion=success;duration_ms=([0-9]+)\]`)

func read(files ...string) {
	var parts []io.Reader
	for _, file := range files {
		f, err := os.Open(file)
		check(err)
		defer f.Close()
		parts = append(parts, f)
	}
	cmd := exec.Command("xz", "-dc")
	cmd.Stdin = io.MultiReader(parts...)
	cmd.Stderr = os.Stderr
	pipe, err := cmd.StdoutPipe()
	check(err)
	check(cmd.Start())
	stream := tar.NewReader(pipe)
	var data struct {
		Jobs  []job
		Count int `json:"total_count"`
	}
	logs := map[string]string{}
	stages := map[string][]byte{}
	for {
		h, e := stream.Next()
		if e == io.EOF {
			break
		}
		check(e)
		file := strings.TrimPrefix(h.Name, "./")
		switch file {
		case "jobs-attempt-1.json", "jobs.json", "api/jobs.json", "hosted/jobs.json":
			if len(data.Jobs) > 0 {
				panic(file)
			}
			check(json.NewDecoder(stream).Decode(&data))
		default:
			if strings.HasPrefix(file, "artifacts/native-timings-") && (strings.HasSuffix(file, "/stages.tsv") || strings.HasSuffix(file, "/required-tests.xml")) {
				stages[file], err = io.ReadAll(stream)
				check(err)
			} else if strings.HasSuffix(file, ".log") && !strings.HasPrefix(file, "artifacts/") {
				b, e := io.ReadAll(stream)
				check(e)
				if m := setup.FindSubmatch(b); m != nil {
					logs[path.Base(file)] = string(m[1])
				}
			}
		}
	}
	_, err = io.Copy(io.Discard, pipe)
	check(err)
	check(cmd.Wait())
	if len(data.Jobs) == 0 || len(data.Jobs) != data.Count {
		panic(files)
	}
	retained := 0
	for _, j := range data.Jobs {
		// Fourteen rows have new IDs but refer to retained executions. See closure.json.
		if j.Attempt == 2 && j.ID != 150684258352 && j.ID != 150685627147 {
			if j.Run != 48956426210 || !j.Completed.Before(j.Created) || j.Conclusion != "success" {
				panic(j.ID)
			}
			retained++
			continue
		}
		if j.Created.IsZero() || j.Started.Before(j.Created) || j.Completed.Before(j.Started) || len(j.Labels) != 1 {
			panic(j.ID)
		}
		queue := int(j.Started.Sub(j.Created) / time.Second)
		work := j.seconds()
		if j.Runner == 0 {
			if len(j.Steps) != 0 || (j.Conclusion != "cancelled" && j.Conclusion != "skipped") {
				panic(j.ID)
			}
			queue, work = queue+work, 0
		}
		upload, comparison := 0, 0
		for _, s := range j.Steps {
			if s.Name == "Run actions/upload-artifact@v4" {
				upload += s.seconds()
			}
			if s.Name == "Compare Debug fixtures" || s.Name == "Compare Release fixtures" || s.Name == "Run the negative differential suite" {
				comparison += s.seconds()
			}
		}
		fmt.Printf("%d\t%d\t%d\t%s\t%s\t%s\t%d\t%d\t%d\t%d", j.Run, j.Attempt, j.ID, j.Name, j.Labels[0], j.Conclusion, queue, work, upload, comparison)
		if (j.Name != "macos-dev" && j.Name != "macos-sanitize") || j.Runner == 0 {
			fmt.Println("\t-\t-\t-\t-\t-\t-")
			continue
		}
		id := fmt.Sprint(j.ID)
		elapsed := ""
		for _, key := range []string{id + ".log", "job-" + id + ".log", j.Name + ".log", id + "-" + j.Name + ".log"} {
			if value := logs[key]; value != "" {
				if elapsed != "" {
					panic(id)
				}
				elapsed = value
			}
		}
		if elapsed == "" {
			panic(id)
		}
		dir := "artifacts/native-timings-" + strings.TrimPrefix(j.Name, "macos-") + "-a1/"
		fmt.Print("\t", elapsed)
		lines := strings.Split(string(stages[dir+"stages.tsv"]), "\n")
		if len(lines) < 4 {
			panic(id)
		}
		for i, suffix := range []string{"CMake configure", "build", "CTest"} {
			fields := strings.Split(lines[i+1], "\t")
			if len(fields) != 3 || !strings.HasSuffix(fields[0], " Debug "+suffix) {
				panic(id)
			}
			fmt.Print("\t", fields[1])
		}
		var tests suite
		check(xml.Unmarshal(stages[dir+"required-tests.xml"], &tests))
		for _, names := range [][]string{
			{"compilation_scalability_summary", "windows_reference_runner", "differential_coverage", "instruction_qualification_validation", "instruction_qualification_evidence", "entry_lifecycle_evidence"},
			{"native_console", "native_executable", "guest_image", "guest_stack"},
		} {
			sum := 0.0
			for _, name := range names {
				count := 0
				for _, t := range tests.Tests {
					if t.Name == name {
						sum += t.Seconds
						count++
					}
				}
				if count != 1 {
					panic(name)
				}
			}
			fmt.Printf("\t%.3f", sum)
		}
		fmt.Println()
	}
	if data.Jobs[0].Attempt == 2 && retained != 14 {
		panic(files)
	}
}

func main() {
	check(os.Chdir("docs/research"))
	fmt.Println("run\tattempt\tjob\tname\tlabel\tresult\tqueue_s\tassigned_s\tupload_s\tcomparison_s\tsetup_ms\tconfigure_s\tbuild_s\tctest_s\tportable_sample_s\tdarwin_sample_s")
	const app = "application-workloads/"
	const ci = "compilation-validation/"
	for _, n := range []string{"", "second-", "third-", "fourth-", "fifth-"} {
		read(app + "a1-exec1/evidence/" + n + "hosted-receipts.tar.xz")
	}
	for _, n := range []string{"", "second-", "third-"} {
		read(app + "a1-cpu2/evidence/hosted-" + n + "receipts.tar.xz")
	}
	read(ci + "ci6c/hosted-receipts.tar.xz")
	const prefix = ci + "ci6c3/hosted-receipts.tar.xz.part-0"
	read(prefix+"0", prefix+"1", prefix+"2")
	read(ci + "ci6c3/attempt-2/attempt-2.tar.xz")
	for _, n := range []string{"attempt-1", "fresh-campaign"} {
		read(app + "a1-2/" + n + "/evidence.tar.xz")
	}
}
