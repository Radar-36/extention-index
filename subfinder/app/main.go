package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"os"
	"os/signal"
	"path/filepath"
	"syscall"
	"time"
)

func execute(ctx context.Context) (runErr error) {
	return executeInWorkspace(ctx, "/workspace")
}

func executeInWorkspace(ctx context.Context, workspace string) (runErr error) {
	outputDir := filepath.Join(workspace, "output")
	outputFile := filepath.Join(outputDir, "result.json")
	for _, path := range []string{outputFile, outputFile + ".tmp"} {
		if err := os.Remove(path); err != nil && !errors.Is(err, os.ErrNotExist) {
			return fmt.Errorf("remove previous output: %w", err)
		}
	}
	input, err := os.Open(filepath.Join(workspace, "input.json"))
	if err != nil {
		return fmt.Errorf("read input: %w", err)
	}
	defer func() { runErr = errors.Join(runErr, input.Close()) }()
	cfg, err := parseInputs(input)
	if err != nil {
		return err
	}
	providerFile := "/run/radar36/secrets/provider-config"
	info, err := os.Stat(providerFile)
	switch {
	case errors.Is(err, os.ErrNotExist):
		providerFile = ""
	case err != nil:
		return fmt.Errorf("read provider mount: %w", err)
	case !info.Mode().IsRegular() || info.Size() > 65536:
		return fmt.Errorf("provider configuration must be a regular file of at most 64 KiB: %w", errInput)
	}
	started := time.Now()
	if cfg.detailedProgress {
		slog.Info("subfinder.progress", "phase", "enumeration", "elapsed_ms", int64(0))
	}
	slog.Info("subfinder.started", "provider_config_supplied", providerFile != "", "coverage", "partial")
	output, err := runSubfinder(ctx, cfg, providerFile)
	if err != nil {
		return err
	}
	if cfg.detailedProgress {
		slog.Info("subfinder.progress", "phase", "parsing", "elapsed_ms", time.Since(started).Milliseconds(), "native_output_bytes", len(output))
	}
	data, err := parseResults(bytes.NewReader(output), cfg.domain)
	if err != nil {
		return err
	}
	result := runResult{
		Schema: "radar36.result/v1", Status: "ok", Subfinder: data,
		Summary: fmt.Sprintf("Subfinder returned %d scoped hostnames. Passive coverage is partial; unavailable providers and source errors may omit results. No liveness or vulnerability conclusion.", len(data.Subdomains)),
	}
	encoded, err := json.Marshal(result)
	if err != nil {
		return fmt.Errorf("encode result: %w", err)
	}
	if len(encoded) > 4<<20 {
		return fmt.Errorf("encoded result exceeds 4 MiB: %w", errOutput)
	}
	if err := os.MkdirAll(outputDir, 0o700); err != nil {
		return fmt.Errorf("create output: %w", err)
	}
	if err := os.WriteFile(outputFile+".tmp", encoded, 0o600); err != nil {
		return fmt.Errorf("stage result: %w", err)
	}
	if err := os.Rename(outputFile+".tmp", outputFile); err != nil {
		return fmt.Errorf("publish result: %w", err)
	}
	if cfg.detailedProgress {
		sources := make(map[string]struct{})
		for _, reported := range data.Sources {
			for _, source := range reported {
				sources[source] = struct{}{}
			}
		}
		slog.Info("subfinder.progress", "phase", "complete", "elapsed_ms", time.Since(started).Milliseconds(), "scoped_hosts", len(data.Subdomains), "reported_sources", len(sources), "dropped_records", data.Dropped)
	}
	slog.Info("subfinder.completed", "hosts", len(data.Subdomains), "dropped_records", data.Dropped, "coverage", "partial")
	return nil
}

func main() {
	slog.SetDefault(slog.New(slog.NewJSONHandler(os.Stderr, nil)))
	if len(os.Args) == 2 && os.Args[1] == "--help" {
		fmt.Println("Radar36 Subfinder adapter: /app/run reads /workspace/input.json and writes /workspace/output/result.json")
		return
	}
	if len(os.Args) != 1 {
		slog.Warn("subfinder.arguments_rejected")
		os.Exit(2)
	}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	if err := execute(ctx); err != nil {
		slog.Error("subfinder.failed", "error", err.Error())
		os.Exit(1)
	}
}
