package cteststage

import (
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"syscall"
	"time"
)

type product struct {
	Target        string
	Device, Inode uint64
	SHA256        string
}

func digestProduct(path string) (string, error) {
	return digestRegular(path, 2<<30, !strings.HasPrefix(path, "/usr/bin/"))
}

// Keep the registered spelling as the key even for framework interpreters.
// Runtime-generated PE fixtures are outputs, never trusted build products.
func (a *operation) products(commands [][]string) error {
	files := map[string]product{}
	add := func(name string) error {
		if _, ok := files[name]; ok {
			return nil
		}
		target, err := filepath.EvalSymlinks(name)
		if err != nil {
			return err
		}
		if strings.HasPrefix(name, a.dir+"/") && name != target {
			return fmt.Errorf("indirect build product %s", name)
		}
		info, err := os.Stat(target)
		if err != nil {
			return err
		}
		if !info.Mode().IsRegular() {
			return fmt.Errorf("nonregular product %s", name)
		}
		hash, err := digestProduct(target)
		if err != nil {
			return err
		}
		id := info.Sys().(*syscall.Stat_t)
		files[name] = product{target, uint64(id.Dev), id.Ino, hash}
		return nil
	}
	if a.live.Fixture {
		if err := add(a.dir + "/fixture"); err != nil {
			return err
		}
	} else {
		for _, base := range []string{"forge", "libforge_core.a", "libforge_runtime.a", "libforge_startup.a", "tests/lift_contract", "tests/recovery_contract"} {
			if err := add(a.dir + "/" + base); err != nil {
				return err
			}
		}
		if err := add("/usr/bin/xcrun"); err != nil {
			return err
		}
		for _, argv := range commands {
			if !filepath.IsAbs(argv[0]) {
				return errors.New("unbound test executable")
			}
			for i, path := range argv {
				if !filepath.IsAbs(path) || strings.HasPrefix(path, a.dir+"/fixtures/") || strings.HasPrefix(path, a.live.BuildRoot+"/tmp") {
					continue
				}
				if i > 0 {
					if st, e := os.Stat(path); e == nil && st.IsDir() {
						continue
					}
					if !strings.HasPrefix(path, a.dir+"/") && !strings.HasPrefix(path, a.live.Source+"/") && !strings.Contains(path, "/bin/") {
						continue
					}
				}
				if err := add(path); err != nil {
					return err
				}
			}
		}
	}
	a.record.Products = files
	return nil
}

func (a *operation) verifyProducts() error {
	for name, want := range a.record.Products {
		target, err := filepath.EvalSymlinks(name)
		if err != nil || target != want.Target {
			return fmt.Errorf("changed product path %s", name)
		}
		info, err := os.Stat(target)
		if err != nil {
			return err
		}
		id := info.Sys().(*syscall.Stat_t)
		hash, err := digestProduct(target)
		if err != nil || hash != want.SHA256 || uint64(id.Dev) != want.Device || id.Ino != want.Inode {
			return fmt.Errorf("changed product %s", name)
		}
	}
	return nil
}

func (a *operation) checkSource() error {
	start := time.Now()
	defer func() { a.record.SourceChecks += time.Since(start).Nanoseconds() }()
	return a.live.verifySource()
}
