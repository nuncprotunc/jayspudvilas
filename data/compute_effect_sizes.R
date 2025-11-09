#!/usr/bin/env Rscript

suppressPackageStartupMessages({
  if (!requireNamespace("jsonlite", quietly = TRUE)) {
    stop("Package 'jsonlite' is required. Install it with install.packages('jsonlite').", call. = FALSE)
  }
})

# Data available on request
# Anonymized pre/post assessment scores for 2025 cohort
# Mathematics: n = 22 students
# Reading: n = 21 students
# Contact: jay@jayspudvilas.com

math_pre <- NULL  # scores removed
math_post <- NULL  # scores removed

reading_pre <- NULL  # scores removed
reading_post <- NULL  # scores removed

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
  compute_summary(math_pre, math_post, "Mathematics"),
  compute_summary(reading_pre, reading_post, "Reading")
)

output_path <- file.path("data", "results.json")
jsonlite::write_json(summaries, output_path, pretty = TRUE, auto_unbox = TRUE)

message("Computed effect sizes:")
print(do.call(rbind, lapply(summaries, as.data.frame)), row.names = FALSE)

message(sprintf("Summary JSON written to %s", output_path))
