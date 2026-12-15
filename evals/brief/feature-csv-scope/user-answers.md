# Simulated user, feature-csv-scope

The test driver answers the brief writer's questions from this sheet and from nothing else. It reveals a line only when a question asks about that topic. For a question the sheet does not cover, the answer is "yes, go with your recommendation".

- Default output: "Text stays the default and must not change by a single byte. A cron script parses it."
- Other formats such as json or tsv: "No. Only csv. `--format json` or any other value is an error. I don't want options I didn't ask for."
- Other new flags, such as an output file: "No."
- The `invoice` command: "Leave invoice alone. No new options there."
- How hours look in the csv: "A plain number with two decimals and no `h`, so the spreadsheet can sum it."
- Project names with a comma: "That can happen, for example `acme,inc`. The CSV has to stay valid."
- Git: "Commit on the current branch. No push, no PR."
