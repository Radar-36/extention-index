package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"regexp"
	"strconv"
	"strings"
)

var errInput = errors.New("invalid Subfinder input")

var dnsLabel = regexp.MustCompile(`^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$`)

type scanConfig struct {
	detailedProgress bool
	domain           string
	project          string
	minutes          int
	rate             int
}

type envelope struct {
	Inputs []struct {
		ID    string          `json:"id"`
		Value json.RawMessage `json:"value"`
		Data  struct {
			ProjectSlug string `json:"project_slug"`
		} `json:"data"`
	} `json:"inputs"`
}

func canonicalDomain(raw string) (string, error) {
	domain := strings.TrimSuffix(strings.ToLower(strings.TrimSpace(raw)), ".")
	if len(domain) > 253 || !strings.Contains(domain, ".") || net.ParseIP(domain) != nil {
		return "", fmt.Errorf("domain must be an ASCII DNS name, not a URL or IP: %w", errInput)
	}
	for _, label := range strings.Split(domain, ".") {
		if !dnsLabel.MatchString(label) {
			return "", fmt.Errorf("invalid DNS label: %w", errInput)
		}
	}
	return domain, nil
}

func parseInputs(reader io.Reader) (scanConfig, error) {
	raw, err := io.ReadAll(io.LimitReader(reader, (1<<20)+1))
	if err != nil {
		return scanConfig{}, fmt.Errorf("read envelope: %w", err)
	}
	if len(raw) > 1<<20 {
		return scanConfig{}, fmt.Errorf("envelope exceeds 1 MiB: %w", errInput)
	}
	var doc envelope
	if err := json.Unmarshal(raw, &doc); err != nil {
		return scanConfig{}, fmt.Errorf("decode envelope: %w", errInput)
	}
	cfg := scanConfig{minutes: 5, rate: 5}
	seen := make(map[string]bool)
	for _, input := range doc.Inputs {
		if seen[input.ID] {
			return scanConfig{}, fmt.Errorf("duplicate input: %w", errInput)
		}
		seen[input.ID] = true
		switch input.ID {
		case "detailed-progress":
			switch strings.TrimSpace(string(input.Value)) {
			case "true":
				cfg.detailedProgress = true
			case "false":
				cfg.detailedProgress = false
			default:
				return scanConfig{}, fmt.Errorf("detailed-progress must be a boolean: %w", errInput)
			}
		case "project":
			cfg.project = strings.TrimSpace(input.Data.ProjectSlug)
		case "domain", "max-time", "rate":
			var value string
			if err := json.Unmarshal(input.Value, &value); err != nil {
				return scanConfig{}, fmt.Errorf("%s must be a string: %w", input.ID, errInput)
			}
			if input.ID == "domain" {
				cfg.domain, err = canonicalDomain(value)
				if err != nil {
					return scanConfig{}, err
				}
				continue
			}
			switch value {
			case "1", "5", "10":
				limit, conversionErr := strconv.Atoi(value)
				if conversionErr != nil {
					return scanConfig{}, fmt.Errorf("convert limit: %w", conversionErr)
				}
				if input.ID == "rate" {
					cfg.rate = limit
				} else {
					cfg.minutes = limit
				}
			default:
				return scanConfig{}, fmt.Errorf("%s must be 1, 5 or 10: %w", input.ID, errInput)
			}
		default:
			// Secrets come only from the platform's fixed mount, never envelope text.
		}
	}
	if cfg.project == "" || cfg.domain == "" {
		return scanConfig{}, fmt.Errorf("hydrated project and explicit domain are required: %w", errInput)
	}
	return cfg, nil
}
