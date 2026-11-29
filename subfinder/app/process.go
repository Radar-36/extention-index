package main

import (
	"bytes"
	"context"
	"fmt"
	"io"
	"log/slog"
	"os/exec"
	"strconv"
	"time"
)

const maxSubfinderOutputBytes = 4 << 20

type boundedOutput struct {
	buffer   bytes.Buffer
	exceeded bool
}

func (output *boundedOutput) Write(data []byte) (int, error) {
	if len(data) == 0 {
		return 0, nil
	}
	remaining := maxSubfinderOutputBytes - output.buffer.Len()
	if remaining <= 0 {
		output.exceeded = true
		return len(data), nil
	}
	if len(data) <= remaining {
		return output.buffer.Write(data)
	}
	written, err := output.buffer.Write(data[:remaining])
	if err != nil {
		return written, fmt.Errorf("buffer Subfinder stdout: %w", err)
	}
	output.exceeded = true
	return len(data), nil
}

func runSubfinder(ctx context.Context, cfg scanConfig, providerFile string) ([]byte, error) {
	args := []string{
		"-d", cfg.domain, "-oJ", "-cs", "-silent", "-nc", "-duc", "-rl", strconv.Itoa(cfg.rate),
		"-timeout", "15", "-max-time", strconv.Itoa(cfg.minutes), "-mr", "1000", "-rsr", "2097152",
	}
	if providerFile != "" {
		args = append(args, "-pc", providerFile)
	}
	deadline, cancel := context.WithTimeout(ctx, time.Duration(cfg.minutes)*time.Minute+30*time.Second)
	defer cancel()
	// #nosec G204 -- Fixed executable and validated DNS/enum arguments, never shell text.
	cmd := exec.CommandContext(deadline, "/usr/local/bin/subfinder", args...)
	var output boundedOutput
	cmd.Stdout = &output
	// Provider diagnostics may contain API credentials; never forward raw stderr.
	cmd.Stderr = io.Discard
	cmd.WaitDelay = 3 * time.Second
	if err := cmd.Start(); err != nil {
		return nil, fmt.Errorf("start Subfinder: %w", err)
	}
	started := time.Now()
	done := make(chan error, 1)
	go func() { done <- cmd.Wait() }()
	ticker := time.NewTicker(10 * time.Second)
	defer ticker.Stop()
	for {
		select {
		case err := <-done:
			if output.exceeded {
				return nil, fmt.Errorf("stdout exceeds 4 MiB: %w", errOutput)
			}
			if err != nil {
				return nil, fmt.Errorf("subfinder execution failed: %w", err)
			}
			return output.buffer.Bytes(), nil
		case <-ticker.C:
			if cfg.detailedProgress {
				slog.Info("subfinder.running", "coverage", "partial", "phase", "enumeration", "elapsed_ms", time.Since(started).Milliseconds())
			} else {
				slog.Info("subfinder.running", "coverage", "partial")
			}
		}
	}
}
