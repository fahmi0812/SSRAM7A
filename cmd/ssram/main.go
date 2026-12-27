package main

import (
	"os"

	"github.com/fahmi0812/SSRAM7A/internal/cli"
)

func main() {
	os.Exit(cli.Run(os.Args[1:], os.Stdout, os.Stderr))
}
