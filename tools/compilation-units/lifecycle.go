//go:build darwin || linux

package main

import "fmt"

type experiment struct {
	ID           string   `json:"id"`
	Optimization string   `json:"optimization,omitempty"`
	Status       string   `json:"status"`
	Reasons      []string `json:"reasons,omitempty"`
}

func expectedExperiments() []experiment {
	rows := []experiment{
		{ID: "preconditions", Status: "not_run"},
		{ID: "O0-positive", Optimization: "O0", Status: "not_run"},
		{ID: "O0-missing-unit", Optimization: "O0", Status: "not_run"},
		{ID: "O0-duplicate-support", Optimization: "O0", Status: "not_run"},
		{ID: "O2-positive", Optimization: "O2", Status: "not_run"},
		{ID: "O2-missing-unit", Optimization: "O2", Status: "not_run"},
		{ID: "O2-duplicate-support", Optimization: "O2", Status: "not_run"},
		{ID: "incompatible-musttail", Status: "not_run"},
	}
	for i := range rows {
		rows[i].Reasons = []string{"Execution not yet attempted."}
	}
	return rows
}

func (c *capture) beginExperiment(id string) error {
	if err := c.ctx.Err(); err != nil {
		return err
	}
	if c.unsafeReason != "" {
		return fmt.Errorf("%s", c.unsafeReason)
	}
	if c.active != "" {
		return fmt.Errorf("experiment %s is already running", c.active)
	}
	for i := range c.report.Experiments {
		row := &c.report.Experiments[i]
		if row.ID == id {
			if row.Status != "not_run" {
				return fmt.Errorf("experiment %s was already attempted", id)
			}
			row.Status, row.Reasons = "running", nil
			c.active, c.report.Status = id, "running"
			c.updateConfigurations()
			return c.save()
		}
	}
	return fmt.Errorf("unknown experiment %s", id)
}

func (c *capture) endExperiment(status string, reasons ...string) error {
	for i := range c.report.Experiments {
		row := &c.report.Experiments[i]
		if row.ID == c.active {
			row.Status, row.Reasons = status, reasons
			c.active = ""
			c.updateConfigurations()
			return c.save()
		}
	}
	return fmt.Errorf("no active experiment")
}

func (c *capture) experiment(id string, execute func() error) error {
	if err := c.beginExperiment(id); err != nil {
		return err
	}
	if err := execute(); err != nil || c.ctx.Err() != nil {
		if err == nil {
			err = c.ctx.Err()
		}
		state := "failed"
		if c.ctx.Err() != nil {
			state = "interrupted"
		}
		if saveErr := c.endExperiment(state, err.Error()); saveErr != nil {
			return fmt.Errorf("%w; retaining experiment outcome: %v", err, saveErr)
		}
		return err
	}
	return c.endExperiment("passed")
}

func (c *capture) updateConfigurations() {
	for i := range c.report.Configurations {
		row := &c.report.Configurations[i]
		row.Status, row.Reasons = "not_run", nil
		passed := 0
		for _, item := range c.report.Experiments {
			if item.Optimization != row.Optimization {
				continue
			}
			switch item.Status {
			case "passed":
				passed++
			case "running", "failed", "interrupted", "blocked":
				row.Status = item.Status
				row.Reasons = append(row.Reasons, item.Reasons...)
			}
		}
		if passed == 3 {
			row.Status = "passed"
		} else if passed > 0 && row.Status == "not_run" {
			row.Status = "running"
			row.Reasons = []string{"Only part of this configuration completed."}
		}
	}
}

func (c *capture) settleExperiments() {
	if c.active != "" {
		state := "failed"
		if c.ctx.Err() != nil {
			state = "interrupted"
		}
		_ = c.endExperiment(state, "Experiment did not complete: "+c.report.Error)
	}
	status := "passed"
	attempted := false
	for _, row := range c.report.Experiments {
		attempted = attempted || row.Status != "not_run"
		switch row.Status {
		case "interrupted":
			status = "interrupted"
		case "failed":
			if status != "interrupted" {
				status = "failed"
			}
		case "blocked":
			if status == "passed" || status == "not_run" {
				status = "blocked"
			}
		case "not_run", "running":
			if status == "passed" {
				status = "not_run"
			}
		}
	}
	if status == "not_run" && attempted {
		status = "interrupted"
		c.report.Reasons = append(c.report.Reasons, "Capture stopped before its required experiment inventory completed.")
	}
	if c.report.Error != "" && status != "interrupted" && status != "blocked" {
		status = "failed"
	}
	c.report.Status = status
	for i := range c.report.Experiments {
		row := &c.report.Experiments[i]
		if row.Status == "not_run" {
			row.Reasons = []string{"Not attempted: capture ended with " + status + "."}
		}
	}
	c.updateConfigurations()
	for i := range c.report.Configurations {
		row := &c.report.Configurations[i]
		if row.Status == "running" {
			row.Status = "interrupted"
			row.Reasons = []string{"Capture ended before this configuration completed."}
		}
		if row.Status == "not_run" && len(row.Reasons) == 0 {
			row.Reasons = []string{"Not attempted: capture ended with " + status + "."}
		}
	}
}
