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
	// Start at the first full JPX reporting week after the April 2022 market reform.
	from := time.Date(2022, 4, 4, 0, 0, 0, 0, time.UTC)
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
	rows := 0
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
		// Export only the combined Tokyo and Nagoya market, excluding the
		// transition week ending 2022-04-01.
		if row[2] != "Tokyo & Nagoya" || row[0] < "2022-04-04" {
			continue
		}
		must(w.Write(row))
		rows++
		weeks[row[0]] = true
	}
	w.Flush()
	must(w.Error())
	must(f.Close())

	manifest := Manifest{
		From: from.Format("2006-01-02"), To: to.Format("2006-01-02"),
		Unit: "thousand yen", Market: "Tokyo & Nagoya",
		Rows: rows, Weeks: len(weeks), Generated: time.Now().UTC().Format(time.RFC3339),
		Note: "Parsed-data export from Insyra. Only Tokyo & Nagoya and weeks starting 2022-04-04 onward are included. Original JPX workbook bytes are not retained by the public DataTable API.",
	}
	b, err := json.MarshalIndent(manifest, "", "  ")
	must(err)
	must(os.WriteFile(filepath.Join(outDir, "manifest.json"), b, 0644))
	fmt.Printf("JPX collection finished: rows=%d weeks=%d\n", manifest.Rows, manifest.Weeks)
}

func must(err error) { if err != nil { panic(err) } }
