#!/usr/bin/env Rscript

suppressPackageStartupMessages({
  if (!requireNamespace("jsonlite", quietly = TRUE)) {
    stop("Package 'jsonlite' is required. Install it with install.packages('jsonlite').", call. = FALSE)
  }
})

# Individual student scores are not published and are not kept in this
# repository. This script reads them from a local file that stays on my machine:
#
#   data/private/scores_2025.csv   (columns: domain, pre, post)
#
# Only the cohort summaries it writes to data/results.json are published.

scores_path <- file.path("data", "private", "scores_2025.csv")
if (!file.exists(scores_path)) {
  stop("Scores file not found: data/private/scores_2025.csv. It is kept out of the repository on purpose.", call. = FALSE)
}
scores <- utils::read.csv(scores_path, stringsAsFactors = FALSE)
math <- scores[scores$domain == "Mathematics", ]
reading <- scores[scores$domain == "Reading", ]

compute_summary <- function(pre, post, domain) {
  n <- length(pre)
  if (length(post) != n) {
    stop(sprintf("Pre/Post length mismatch for %s", domain), call. = FALSE)
  }

  gains <- post - pre
  mean_pre <- mean(pre)
  mean_post <- mean(post)
  mean_gain <- mean(gains)
  sd_gain <- stats::sd(gains)

  d_value <- mean_gain / sd_gain
  j_corr <- 1 - (3 / (4 * n - 9))
  g_value <- d_value * j_corr

  list(
    domain = domain,
    n = n,
    mean_pre = round(mean_pre, 2),
    mean_post = round(mean_post, 2),
    mean_gain = round(mean_gain, 2),
    sd_gain = round(sd_gain, 2),
    d = round(d_value, 2),
    g = round(g_value, 2)
  )
}

summaries <- list(
  compute_summary(math$pre, math$post, "Mathematics"),
  compute_summary(reading$pre, reading$post, "Reading")
)

output_path <- file.path("data", "results.json")
jsonlite::write_json(summaries, output_path, pretty = TRUE, auto_unbox = TRUE)

message("Computed effect sizes:")
print(do.call(rbind, lapply(summaries, as.data.frame)), row.names = FALSE)

message(sprintf("Summary JSON written to %s", output_path))
