package main

import (
	"bufio"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"slices"
	"strings"
)

var errOutput = errors.New("invalid or excessive Subfinder output")

type discoveries struct {
	Review        []string            `json:"review_subdomains"`
	ReviewOmitted int                 `json:"review_omitted"`
	Domain        string              `json:"domain"`
	Subdomains    []string            `json:"subdomains"`
	Sources       map[string][]string `json:"sources"`
	Coverage      string              `json:"coverage"`
	Dropped       int                 `json:"dropped_records"`
}

type runResult struct {
	Schema    string      `json:"schema"`
	Status    string      `json:"status"`
	Summary   string      `json:"summary"`
	Subfinder discoveries `json:"subfinder"`
}

func parseResults(reader io.Reader, domain string) (discoveries, error) {
	result := discoveries{Domain: domain, Subdomains: []string{}, Sources: make(map[string][]string), Coverage: "partial"}
	scanner := bufio.NewScanner(reader)
	scanner.Buffer(make([]byte, 4096), 64<<10)
	for scanner.Scan() {
		var record struct {
			Host    string   `json:"host"`
			Source  string   `json:"source"`
			Sources []string `json:"sources"`
		}
		if err := json.Unmarshal(scanner.Bytes(), &record); err != nil {
			return discoveries{}, fmt.Errorf("malformed JSONL record: %w", errOutput)
		}
		host, err := canonicalDomain(record.Host)
		if err != nil || (host != domain && !strings.HasSuffix(host, "."+domain)) {
			result.Dropped++
			continue
		}
		if _, exists := result.Sources[host]; !exists {
			if len(result.Subdomains) >= 10000 {
				return discoveries{}, fmt.Errorf("over 10000 hostnames: %w", errOutput)
			}
			result.Subdomains = append(result.Subdomains, host)
			result.Sources[host] = []string{}
		}
		for _, source := range append(record.Sources, record.Source) {
			if len(source) > 64 || !dnsLabel.MatchString(source) || slices.Contains(result.Sources[host], source) {
				continue
			}
			if len(result.Sources[host]) >= 128 {
				return discoveries{}, fmt.Errorf("excessive source list: %w", errOutput)
			}
			result.Sources[host] = append(result.Sources[host], source)
		}
	}
	if err := scanner.Err(); err != nil {
		return discoveries{}, fmt.Errorf("read JSONL: %w", err)
	}
	slices.Sort(result.Subdomains)
	result.Review = []string{}
	budget := 0
	for _, host := range result.Subdomains {
		if len(result.Review) >= 256 || budget+len(host)+30 > 3500 {
			break
		}
		result.Review = append(result.Review, host)
		budget += len(host) + 30
	}
	result.ReviewOmitted = len(result.Subdomains) - len(result.Review)
	for _, sources := range result.Sources {
		slices.Sort(sources)
	}
	return result, nil
}
