package main

import (
	"context"
	"encoding/csv"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strconv"
	"time"

	"github.com/HazelnutParadise/insyra/datafetch"
)

type Manifest struct {
	From string `json:"from"`
	To string `json:"to"`
	Unit string `json:"unit"`
	Market string `json:"market"`
	Rows int `json:"rows"`
	Weeks int `json:"weeks"`
	Generated string `json:"generated_utc"`
	Note string `json:"note"`
}

func main() {
	from := time.Date(2022, 4, 1, 0, 0, 0, 0, time.UTC)
	to := time.Date(2026, 12, 11, 0, 0, 0, 0, time.UTC)

	client, err := datafetch.JPX(datafetch.TWStockConfig{
		Timeout: 30 * time.Second,
		Interval: 3 * time.Second,
		Retries: 3,
		RetryBackoff: 2 * time.Second,
	})
	must(err)

	ctx, cancel := context.WithTimeout(context.Background(), 80*time.Minute)
	defer cancel()
	table, err := client.InvestorTypesContext(ctx, from, to, datafetch.JPXUnitValue)
	must(err)

	outDir := "output"
	must(os.MkdirAll(outDir, 0755))
	f, err := os.Create(filepath.Join(outDir, "jpx_investor_types.csv"))
	must(err)
	w := csv.NewWriter(f)
	must(w.Write([]string{"WeekStart","WeekEnd","Market","Investor","Sales_thousand_yen","Purchases_thousand_yen","Balance_thousand_yen","Total_thousand_yen"}))

	names := []string{"WeekStart","WeekEnd","Market","Investor","Sales","Purchases","Balance","Total"}
	cols := make([][]any, len(names))
	for i, name := range names {
		col := table.GetColByName(name)
		if col == nil { panic("missing column: " + name) }
		cols[i] = col.Data()
	}
	weeks := map[string]bool{}
	for i := 0; i < table.NumRows(); i++ {
		row := make([]string, 8)
		for j := range names {
			switch x := cols[j][i].(type) {
			case time.Time:
				row[j] = x.Format("2006-01-02")
			case int64:
				row[j] = strconv.FormatInt(x, 10)
			default:
				row[j] = fmt.Sprint(x)
			}
		}
		must(w.Write(row))
		if row[2] == "Tokyo & Nagoya" { weeks[row[0]] = true }
	}
	w.Flush()
	must(w.Error())
	must(f.Close())

	manifest := Manifest{
		From: from.Format("2006-01-02"), To: to.Format("2006-01-02"),
		Unit: "thousand yen", Market: "Tokyo & Nagoya",
		Rows: table.NumRows(), Weeks: len(weeks), Generated: time.Now().UTC().Format(time.RFC3339),
		Note: "Parsed-data export from Insyra. The public DataTable API does not expose original JPX workbook bytes; this is not a raw-source archive.",
	}
	b, err := json.MarshalIndent(manifest, "", "  ")
	must(err)
	must(os.WriteFile(filepath.Join(outDir, "manifest.json"), b, 0644))
	fmt.Printf("JPX collection finished: rows=%d weeks=%d\n", manifest.Rows, manifest.Weeks)
}

func must(err error) { if err != nil { panic(err) } }
