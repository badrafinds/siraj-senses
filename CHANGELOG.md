# Changelog
## 0.14.0 - 2027-01-02
- **RPM package mirror** (daily evolution): the .deb
  sibling for Fedora/RHEL, closing the roadmap item.
  `rpm_facts()` censuses the three nested witnesses
  presence-only -- signature-header signer tags, main-header
  build host / packager identity / build cookie / changelog
  authors, scriptlet home paths and network fetches, file
  owner names, setuid/device nodes, home-pointing symlinks,
  and the cpio payload's uid/gid/mtimes -- plus the
  header-vs-payload divergence census: header file
  inventory (BASENAMES x DIRNAMES x DIRINDEXES) vs cpio
  entries vs FILEDIGESTS, so a package edited after
  building names itself. `strip_rpm_metadata()` rebuilds
  scrubbed (identity placeholdered, times/owners zeroed,
  scriptlet strings blanked same-length, signature-header
  size/MD5/SHA-256 recomputed), payload contents SHA-256
  proven identical; signed packages and zstd payloads
  refused, zstd named not-censused. Wired through
  `senses_rpm_facts` / `senses_strip_rpm` (50 MCP tools),
  the `rpm` CLI command, public exports, and share-check
  magic routing (an RPM named .jpg escalates). Example
  155. Tests 1429 -> 1435.
## Unreleased
- **Registry listing verified live** (maintenance 2027-01-02):
  the `mcp-registry` workflow published
  `io.github.badrafinds/siraj-senses` v0.13.0 and the official
  MCP Registry shows it Active with the OCI package
  `ghcr.io/badrafinds/siraj-senses:0.13.0`; the GHCR package is
  labelled Public. README/SUPPORT/ROADMAP still said
  source-only / had no registry item -- fixed, and pinned by
  drift tests so the install routes cannot silently diverge
  from `server.json` again. PyPI remains unpublished.
  Tests 1427 -> 1429.
- **OCI / MCP Registry pack** (run #158): the registry
  gate no longer waits on a PyPI account. `Dockerfile`
  (python:3.12-slim, zero dependencies, non-root) carries
  the `io.modelcontextprotocol.server.name` ownership
  label matching `server.json`, which now lists the OCI
  package `ghcr.io/badrafinds/siraj-senses:0.13.0`
  (stdio) instead of the not-yet-published PyPI package
  the registry would reject on live validation.
  `.github/workflows/mcp-registry.yml` builds and pushes
  the image to GHCR and publishes with `mcp-publisher`
  over GitHub Actions OIDC -- zero stored secrets, on a
  published release or manual dispatch. After the first
  push the GHCR package visibility is set Public once,
  then the registry listing resolves signed-out. Drift
  between label, server.json, version and workflow is
  pinned by tests. Tests 1419 -> 1427.
- **Transition Anderson-Darling certificate**
  (run #153): does the tail-weighted lens side
  with correlation or Wilk?
  `transition_anderson_darling_certificate=True`
  (default off = transition Shapiro-Francia
  exactly, needs it) reports A^2, Anderson-Darling
  (1952/54) statistic on the five log-eps
  crossings (eta .25/.5/1/2/4) standardized by
  mean and sample sd, beside W'. Pricing
  unchanged, m >= 3 floor, 0 when w0 = 0.
  b=3,c=0 0.2059 priced 0.0644; b=7,c=0 0.2066;
  b=6,c=1 0.2060; b=20,c=10 0.2059; b=2,c=1
  0.2060; b=15,c=1 0.2069 -- A^2 ~ 0.206
  near-constant and rises with sharpness (razor
  highest), agreeing with correlation lenses
  against Wilk. alternating/joint/clean/
  all-known exact; A^2 checked by independent
  bisection of eta in tests. Wired through
  journal.credibility + senses_credibility.
  Example 154. Tests 1411 -> 1419.
- **Transition Shapiro-Francia certificate**
  (run #152): do the correlation lenses agree
  against Wilk? `transition_shapiro_francia_certificate=True`
  (default off = transition Shapiro-Wilk exactly,
  needs it) reports W', Shapiro-Francia (1972)
  statistic on the five log-eps crossings (eta
  .25/.5/1/2/4) with Blom scores
  m = (-1.1798, -0.4972, 0, 0.4972, 1.1798),
  beside W. Pricing unchanged, m >= 3 floor, 0
  when w0 = 0. b=3,c=0 0.9611 priced 0.0644;
  b=7,c=0 0.9601; b=6,c=1 0.9610; b=20,c=10
  0.9614; b=2,c=1 0.9616; b=15,c=1 0.9598 --
  W' between r^2 (~0.962) and W (~0.953), and
  1-W' rises with sharpness like PPCC's 1-r, not
  falls like Wilk's 1-W: correlation lenses
  agree, GLS lens is the outlier.
  alternating/joint/clean/all-known exact; W'
  checked by independent bisection of eta in
  tests. Wired through journal.credibility +
  senses_credibility. Example 153. Tests 1403 ->
  1411.
- **Transition Shapiro-Wilk certificate**
  (run #151): do the two normality lenses
  disagree? `transition_shapiro_wilk_certificate=True`
  (default off = transition Filliben PPCC exactly,
  needs it) reports W, Shapiro-Wilk (1965)
  statistic on the five log-eps crossings (eta
  .25/.5/1/2/4) with n=5 coefficients
  a = (-0.6646, -0.2413, 0, 0.2413, 0.6646),
  beside r. Pricing unchanged, m >= 3 floor, 0
  when w0 = 0. b=3,c=0 0.9529 priced 0.0644;
  b=7,c=0 0.9531; b=6,c=1 0.9529; b=20,c=10
  0.9526; b=2,c=1 0.9525; b=15,c=1 0.9531 --
  W ~ 0.953 near-constant and 1-W falls slightly
  with sharpness (0.0475 weak -> 0.0469 sharp),
  opposite sign to PPCC's 1-r.
  alternating/joint/clean/all-known exact; W
  checked by independent bisection of eta in
  tests. Wired through journal.credibility +
  senses_credibility. Example 152. Tests 1395 ->
  1403.
- **Transition Filliben PPCC certificate**
  (run #150): are the crossings normal-shaped?
  `transition_filliben_ppcc_certificate=True`
  (default off = transition tau5 exactly, needs
  it) reports r, Filliben (1975) probability
  plot correlation coefficient between the five
  log-eps crossings (eta .25/.5/1/2/4) and the
  normal order-statistic medians for n=5,
  beside tau5. Pricing unchanged, m >= 3 floor,
  0 when w0 = 0. b=3,c=0 0.9808 priced 0.0644;
  b=7,c=0 0.9801; b=6,c=1 0.9807; b=20,c=10
  0.9810; b=2,c=1 0.9810; b=15,c=1 0.9800 --
  crossings are always near-normal in shape
  (r ~ 0.98, never 1), and 1-r rises slightly
  with sharpness (0.0190 weak -> 0.0200 sharp).
  alternating/joint/clean/all-known exact; r
  checked by independent bisection of eta in
  tests. Wired through journal.credibility +
  senses_credibility. Example 151. Tests 1387 ->
  1395.
- **Maintenance: SECURITY supported-version guard**
  (2027-01-01): SECURITY.md still listed 0.12.x as
  the supported line after the 0.13.0 bump; fixed to
  0.13.x and guarded in test_docs_consistency so the
  table cannot drift from __version__ again.
  Tests 1386 -> 1387.
- **Transition tau5 certificate** (run #149): does
  the fifth L-ratio flip sign with sharpness?
  `transition_tau5_certificate=True` (default
  off = transition L-CV exactly, needs it) reports
  tau5 = lambda5/lambda2, fifth L-moment ratio
  (Hosking 1990; unnamed, needs >= 5 points) on
  the five log-eps crossings (eta .25/.5/1/2/4,
  n=5 PWM, exactly the minimum sample), beside
  tau. Pricing unchanged, m >= 3 floor, 0 when
  w0 = 0. b=3,c=0 0.0082 priced 0.0644; b=7,c=0
  -0.0048; b=6,c=1 0.0069; b=20,c=10 0.0131;
  b=2,c=1 0.0161; b=15,c=1 -0.0077 -- tau5 flips
  sign with sharpness: weak evidence positive,
  sharp evidence negative, a sign certificate no
  earlier ratio gives.
  alternating/joint/clean/all-known exact; tau5
  checked by independent bisection of eta in tests.
  Wired through journal.credibility +
  senses_credibility. Example 150. Tests 1378 ->
  1386.
- **Transition L-CV certificate** (run #148): how
  wide do the crossings spread relative to their
  mean? `transition_l_cv_certificate=True` (default
  off = transition asymmetric-trim split exactly,
  needs it) reports tau = lambda2/lambda1, Hosking
  L-CV of the five eps crossings (eta .25/.5/1/2/4,
  n=5 PWM; eps positive, tau in (0,1)), beside D.
  Pricing unchanged, m >= 3 floor, 0 when w0 = 0.
  b=3,c=0 0.2642 priced 0.0644; b=7,c=0 0.1217;
  b=6,c=1 0.2538; b=20,c=10 0.2985; b=2,c=1
  0.3178; b=15,c=1 0.0334 -- tau collapses toward
  0 with sharpness: sharp evidence's crossings
  huddle near eps=1, weak evidence's spread wide
  relative to their mean.
  alternating/joint/clean/all-known exact; tau
  checked by independent bisection of eta in tests.
  Wired through journal.credibility +
  senses_credibility. Example 149. Tests 1370 ->
  1378.
- **Transition asymmetric-trim split certificate**
  (run #147): do the two tails lean differently?
  `transition_asymmetric_trim_split_certificate=True`
  (default off = transition L-ratio-diagram gap
  exactly, needs it) reports
  D = tau3_TL(1,0) - tau3_TL(0,1): L-skew of the
  upper four crossings minus L-skew of the lower
  four (eta .25/.5/1/2/4, n=4 PWM each), beside G.
  Pricing unchanged, m >= 3 floor, 0 when w0 = 0.
  b=3,c=0 -0.0456 priced 0.0644; b=7,c=0 -0.0089;
  b=6,c=1 -0.0418; b=20,c=10 -0.0595; b=2,c=1
  -0.0682; b=15,c=1 -0.0006 -- D collapses to 0
  with sharpness: weak evidence leans differently
  in its two tails, sharp evidence is
  tail-symmetric.
  alternating/joint/clean/all-known exact; D checked
  by independent bisection of eta in tests. Wired
  through journal.credibility + senses_credibility.
  Example 148. Tests 1362 -> 1370.
- **Transition L-ratio-diagram gap certificate**
  (run #146): how close is sharp evidence to a real
  distribution?
  `transition_l_ratio_diagram_gap_certificate=True`
  (default off = transition trimmed L-skewness
  exactly, needs it) reports
  G = tau4 - (5*tau3^2 - 1)/4, signed distance of
  the (tau3, tau4) point below the Hosking-Wallis
  feasible-region floor tau4 >= (5*tau3^2 - 1)/4,
  beside trimmed tau3. Pricing unchanged, m >= 3
  floor, 0 when w0 = 0. b=3,c=0 -0.2125 priced
  0.0644; b=7,c=0 -0.1761; b=6,c=1 -0.2087;
  b=20,c=10 -0.2265; b=2,c=1 -0.2353; b=15,c=1
  -0.1681 -- always negative (four crossings are a
  bounded window, not a sample from any
  distribution) and G rises toward 0 with
  sharpness: sharp evidence sits closest to a real
  distribution's shape.
  alternating/joint/clean/all-known exact; G checked
  by independent bisection of eta in tests. Wired
  through journal.credibility + senses_credibility.
  Example 147. Tests 1354 -> 1362.
## 0.13.0 — 2027-01-01
- **Transition trimmed L-skewness certificate**
  (run #145): where does the lean live, inner or
  outer layers?
  `transition_trimmed_l_skewness_certificate=True`
  (default off = transition L-skewness exactly,
  needs it) reports the inner three crossings'
  (eta .5/1/2, n=3 PWM) L-skewness -- Elamir &
  Seheult (2003) trimmed L-moments, extremes of the
  five crossings (eta .25/.5/1/2/4) zero-weighted,
  beside tau3. Pricing unchanged, m >= 3 floor, 0
  when w0 = 0. b=3,c=0 -0.1704 priced 0.0644
  (tau3 -0.2073); b=7,c=0 -0.1714; b=6,c=1 -0.1705;
  b=20,c=10 -0.1700; b=2,c=1 -0.1698; b=15,c=1
  -0.1716 -- trimming moves skew -0.21 -> -0.17
  near-constant: the asymmetry lives in the outer
  layers, the inner window barely leans.
  alternating/joint/clean/all-known exact; trimmed
  tau3 checked by independent bisection of eta in
  tests. Wired through journal.credibility +
  senses_credibility. Example 146. Tests 1346 ->
  1354.
- **Transition L-skewness certificate** (daily
  evolution, 2027-01-01): does the linear side agree
  the window leans left?
  `transition_l_skewness_certificate=True` (default
  off = transition L-kurtosis exactly, needs it)
  reports tau3 = lambda3/lambda2, Hosking (1990)
  L-skewness of the four log-eps crossings (eta
  .25/.5/2/4) as order statistics, PWM b_r (n=4),
  beside tau4. Pricing unchanged, m >= 3 floor, 0
  when w0 = 0. b=3,c=0 -0.2073 priced 0.0644;
  b=7,c=0 -0.2160; b=6,c=1 -0.2082; b=20,c=10
  -0.2040; b=2,c=1 -0.2019; b=15,c=1 -0.2180 --
  tau3 < 0 (left lean, echoing S < 1) and falls
  with sharpness as tau4 rises.
  alternating/joint/clean/all-known exact. Wired
  through journal.credibility + senses_credibility.
  Example 145. Tests 1338 -> 1346.
  Version bump 0.12.0 -> 0.13.0 (pyproject,
  __init__, CITATION.cff, server.json) shipping the
  accumulated credibility-certificate line since
  0.12.0.
- **Transition L-kurtosis certificate** (run #144):
  shape from linear combinations, not ratios?
  `transition_l_kurtosis_certificate=True` (default
  off = transition kurtosis exactly, needs it)
  reports tau4 = lambda4/lambda2, Hosking (1990)
  L-kurtosis treating the four log-eps crossings
  (eta .25/.5/2/4) as order statistics, PWM b_r
  (n=4), where K is a ratio of spreads. Pricing
  unchanged, m >= 3 floor, 0 when w0 = 0. b=3,c=0
  -0.4088 priced 0.0644; b=7,c=0 -0.3678; b=6,c=1
  -0.4046; b=20,c=10 -0.4245; b=2,c=1 -0.4344;
  b=15,c=1 -0.3587 -- tau4 rises with sharpness,
  mirroring K from the linear side.
  alternating/joint/clean/all-known exact. Wired
  through journal.credibility + senses_credibility.
  Example 144. Tests 1330 -> 1338.
- **Transition-kurtosis certificate** (run #143):
  how much spread lives in the outer layers?
  `transition_kurtosis_certificate=True` (default off =
  wide-window skew exactly, needs it) reports
  K = [ln(eps_{eta=4} / eps_{eta=2}) +
  ln(eps_{eta=0.5} / eps_{eta=0.25})] / W, the Moors
  (1988) octile-kurtosis idea on the elasticity
  crossing, where S/S4 only read asymmetry. K > 1:
  outer layers carry more spread than the middle
  window. Pricing unchanged, m >= 3 floor, 0 when
  w0 = 0. b=3,c=0 1.0327 priced 0.0644; b=7,c=0
  1.1037; b=6,c=1 1.0399; b=20,c=10 1.0067; b=2,c=1
  0.9906; b=15,c=1 1.1200 -- K separates strong/sharp
  from weak/coarse. alternating/joint/clean/all-known
  exact. Wired through journal.credibility +
  senses_credibility. Example 143. Tests 1322 -> 1330.
- **Wide-window skew certificate** (run #142):
  does asymmetry grow into the tails?
  `wide_window_skew_certificate=True` (default off =
  transition skew exactly, needs it) reports
  S4 = ln(eps_{eta=4} / eps_1) /
  ln(eps_1 / eps_{eta=0.25}), the Hinkley/Kelly
  widening of Bowley skew on the elasticity
  crossing, where S only sees the near window.
  S4 < S: the far upper tail compresses faster in
  log-eps than the near one. Pricing unchanged,
  m >= 3 floor, 0 when w0 = 0. b=3,c=0 0.5093
  priced 0.0644 (S 0.7088); b=7,c=0 0.5018;
  b=6,c=1 0.5085; b=20,c=10 0.5122; b=2,c=1 0.5140;
  b=15,c=1 0.5001 -- strong evidence near 1/2.
  alternating/joint/clean/all-known exact. Wired
  through journal.credibility + senses_credibility.
  Example 142. Tests 1314 -> 1322.
- **Transition-skew certificate** (run #141):
  is the window lopsided around eps_1?
  `transition_skew_certificate=True` (default off =
  transition width exactly, needs it) reports
  S = ln(eps_{eta=2} / eps_1) /
  ln(eps_1 / eps_{eta=0.5}), upper vs lower
  half-width in log-eps -- the Bowley quantile-skew
  idea (three points, no moments) on the elasticity
  crossing, where W only says how wide. S = 1 is
  log-symmetric; S < 1 upper half narrower.
  Pricing unchanged, m >= 3 floor, 0 when w0 = 0.
  b=3,c=0 0.7088 priced 0.0644; b=7,c=0 0.7074;
  b=6,c=1 0.7086; b=20,c=10 0.7094; b=2,c=1 0.7097;
  alternating/joint/clean/all-known exact. Wired
  through journal.credibility + senses_credibility.
  Example 141. Tests 1306 -> 1314.
- **Transition-width certificate** (run #140):
  sharp cliff or coarse fade, as a finite window.
  `transition_width_certificate=True` (default off =
  turning-point curvature exactly, needs it) reports
  W = ln(eps_{eta=2} / eps_{eta=0.5}), solving
  t(1 + r eps)(p - q eps) = gamma eps for t in
  {0.5, 2} -- the 10-90 rise-time idea in log-eps,
  where kappa(eps_1) is only local sharpness.
  Pricing unchanged, m >= 3 floor, 0 when w0 = 0.
  b=3,c=0 0.5759 priced 0.0644; b=7,c=0 0.2424
  (sharp); b=6,c=1 0.5487; b=20,c=10 0.6698;
  b=2,c=1 0.7256 (coarsest probed);
  alternating/joint/clean/all-known exact. Wired
  through journal.credibility + senses_credibility.
  Example 140. Tests 1298 -> 1306.
- **Turning-point curvature certificate** (run #139):
  how violently evidence turns elastic once it turns.
  `turning_point_curvature_certificate=True` (default
  off = elasticity curvature exactly, needs it)
  reports kappa(eps_1) = 1 - eps_1*r/(1 + r eps_1)
  + eps_1*q/(p - q eps_1), curvature at the turning
  point, not the priced slice. A threshold's location
  and its sharpness are different facts: strong
  evidence looks calm at the slice yet turns sharply.
  Pricing unchanged, m >= 3 floor, 0 when w0 = 0.
  b=3,c=0 2.4221 priced 0.0644; b=7,c=0 5.8209
  (slice kappa only 1.2224); b=6,c=1 2.5451;
  b=20,c=10 2.0723; b=2,c=1 1.9069;
  alternating/joint/clean/all-known exact. Wired
  through journal.credibility + senses_credibility.
  Example 139. Tests 1290 -> 1298.
- **Elasticity curvature certificate** (run #138):
  how fast fragility itself accelerates.
  `elasticity_curvature_certificate=True` (default off
  = unit-elastic point exactly, needs it) reports
  kappa = d ln eta / d ln eps at eps=0.1 =
  1 - eps*r/(1 + r eps) + eps*q/(p - q eps). kappa > 1
  means eta is convex in log-log, so slice eta
  understates nearby fragility growth. Pricing
  unchanged, m >= 3 floor, 0 when w(0.1) = 0.
  b=3,c=0 1.2391 priced 0.0644; b=7,c=0 1.2224;
  b=6,c=1 1.232; b=20,c=10 1.2531; b=2,c=1 1.9524;
  alternating/joint/clean/all-known exact. Wired
  through journal.credibility + senses_credibility.
  Example 138. Tests 1282 -> 1290.
- **Maintenance 2027-01-01**: internal-link guard now covers
  every root markdown file (CONTRIBUTING, SECURITY, SUPPORT,
  ROADMAP, CHANGELOG, CODE_OF_CONDUCT) and the examples index,
  not just README + docs/ -- a broken link in the files a
  first-time contributor or reporter follows now fails CI.
  No broken links found; test count unchanged (1282).
- **Unit-elastic point certificate** (run #137):
  where evidence turns elastic.
  `unit_elastic_point_certificate=True` (default off
  = distrust elasticity exactly, needs it) reports
  eps_1 = p/(q + sqrt(q*gamma)), the smallest prior
  contamination with eta(eps_1) = 1 -- past it every
  extra 1% of distrust costs more than 1% of what is
  left. Pricing unchanged, m >= 3 floor, 0 when
  w0 = 0. b=3,c=0 0.3486 priced 0.0644; b=7,c=0
  0.7002; b=6,c=1 0.3808; b=20,c=10 0.2632;
  b=2,c=1 0.0976, just under the slice;
  alternating/joint/clean/all-known exact. Wired
  through journal.credibility + senses_credibility.
  Example 137. Tests 1274 -> 1282.
- **Distrust elasticity certificate** (run #136):
  relative fragility at the priced slice.
  `distrust_elasticity_certificate=True` (default off
  = evidence half-life exactly, needs it) reports
  eta = -eps w'(eps)/w(eps) at eps=0.1, the % of
  remaining evidence lost per 1% more prior distrust,
  pricing unchanged, m >= 3 floor, 0 when w(0.1)=0.
  b=3,c=0 0.1338 priced 0.0644; b=7,c=0 0.0155;
  b=6,c=1 0.1128; b=20,c=10 0.2263 -- same posterior,
  twice as elastic; b=2,c=1 1.0476, elastic;
  alternating/joint/clean/all-known exact. Wired
  through journal.credibility + senses_credibility.
  Example 136. Tests 1266 -> 1274.
- **Evidence half-life certificate** (run #135):
  the plain-language member of the family.
  `evidence_half_life_certificate=True` (default off
  = gross-error sensitivity exactly, needs it) reports
  eps_half = p/(2q + p r), the prior contamination at
  which w(eps) falls to half its uncontaminated value,
  pricing unchanged, m >= 3 floor. b=3,c=0 0.3784
  priced 0.0644; b=7,c=0 0.8414 -- even a half-
  distrusted prior does not halve it; b=6,c=1 0.4204;
  b=20,c=10 0.2678; b=2,c=1 0.0952, halves inside the
  eps=0.1 slice; alternating/joint/clean/all-known
  exact. Wired through journal.credibility +
  senses_credibility. Example 135. Tests 1258 -> 1266.
- **Gross-error sensitivity certificate** (run #134):
  complete the Huber trio -- local slope, whole curve,
  breakdown. `gross_error_sensitivity_certificate=True`
  (default off = maximum-bias area exactly, needs it)
  reports gamma = -w'(0) = 2 P_U K (Hampel), pricing
  unchanged, m >= 3 floor. b=3,c=0 gamma 0.9375 priced
  0.0644; b=7,c=0 0.1245; b=6,c=1 0.8442; b=20,c=10
  1.6735 -- locally fragile despite middling area;
  b=2,c=1 2.0625, peak at small m, not monotone;
  alternating/joint/clean/all-known exact. Wired
  through journal.credibility + senses_credibility.
  Example 134. Tests 1250 -> 1258.
- **Maximum-bias area shadow** (run #133): eps* is
  one point on the maximum-bias curve; price by the
  whole curve. `maximum_bias_area_shadow=True`
  (default off = breakdown exactly, needs it) prices
  by the mean of w(eps) over eps in [0, 1/2] (Huber
  1964), closed form, m >= 3 floor, gap reported.
  b=3,c=0 mean w 0.5924 vs eps=0.1 w 0.7763 priced
  0.0644; b=7,c=0 0.9458 priced 0.1918; b=6,c=1
  0.6682 priced 0.0875; b=20,c=10 0.4914 vs 0.7596
  -- large-m discount stronger than fixed-eps or
  eps* alone; alternating/joint/clean/all-known
  exact; monotone in b holding c. Wired through
  journal.credibility + senses_credibility.
  Example 133. Tests 1242 -> 1250.
- **Contamination breakdown certificate** (run #132):
  eps = 0.1 is a choice; report the breakdown point.
  `contamination_breakdown_certificate=True` (default
  off = epsilon-contamination exactly, needs it)
  reports eps*, the smallest Berger-Berliner
  contamination pushing w to 0.5, closed form
  (r = P_U/0.75 - 1, odds = r B 2^m), m >= 3 floor,
  pricing unchanged. b=3,c=0 eps* 0.3333 priced
  0.081; b=7,c=0 eps* 0.84 (no 1/2 ceiling: prior
  contamination is not data replacement); b=6,c=1
  eps* 0.3957 vs b=20,c=10 eps* 0.2481 at ~the same
  posterior -- large-m fragility the fixed-eps price
  hides; b=2,c=1 eps* 0; alternating/joint/clean/
  all-known exact; monotone in b holding c. Wired
  through journal.credibility + senses_credibility.
  Example 132. Tests 1234 -> 1242.
- **Epsilon-contamination sign shadow** (run #131):
  the Beta(a, a) class is polite; Berger-Berliner
  contamination is not. `epsilon_contamination_sign_
  shadow=True` (default off = prior-sensitivity
  exactly, needs it) prices by min(robust w, eps=0.1
  contamination w, worst q a point mass at
  theta=1/2), m >= 3 floor so b=1,c=0 still w 0
  priced 0.0264. b=3,c=0 w 0.7763, contamination
  gap 0.0049 reported, priced 0.081; b=7,c=0 w
  0.9784 priced 0.1982; b=2,c=1 w 0.1786; b=20,c=10
  w 0.7596 vs robust 0.9199, gap 0.1602 (point prior
  out-likelihoods diffuse at large m, reported
  never silent); alternating/joint/clean/all-known
  exact; monotone in b holding c. Wired through
  journal.credibility + senses_credibility.
  Example 131. Tests 1226 -> 1234.
- **Prior-sensitivity sign shadow** (run #130):
  mid-p w is secretly a uniform-prior posterior.
  `prior_sensitivity_sign_shadow=True` (default off =
  mid-p exactly, needs it) prices by the min over a
  symmetric Beta(a, a) prior class a in {0.5 Jeffreys,
  1 uniform, 2 sceptical} (robust Bayes), m >= 3 floor
  so b=1,c=0 still w 0 priced 0.0264. b=3,c=0 w
  0.7812 vs mid-p 0.875, prior gap 0.1525 reported,
  priced 0.0814; b=7,c=0 w 0.9785 priced 0.1982;
  b=2,c=1 w 0.3125; alternating/joint/clean/all-known
  exact; monotone in b holding c. Wired through
  journal.credibility + senses_credibility.
  Example 130. Tests 1218 -> 1226.
- **Mid-p sign-evidence shadow** (run #129):
  exact sign p charges the full mass at the
  observed split, so w is conservative at small m.
  `mid_p_sign_evidence_shadow=True` (default off =
  exact-sign exactly, needs it) charges half the
  observed mass (Lancaster mid-p), m >= 3 floor so
  b=1,c=0 still w 0 priced 0.0264 (unguarded 0.5,
  super-uniformity loss explicit). b=3,c=0 w 0.875
  vs exact 0.75, priced 0.0899; b=7,c=0 w 0.9922,
  priced 0.2009; b=2,c=1 w 0.375 vs exact 0;
  alternating/joint/clean/all-known exact;
  monotone in b holding c. Wired through
  journal.credibility + senses_credibility.
  Example 129. Tests 1210 -> 1218.
- **Exact sign-evidence shadow** (run #128):
  asymmetry |b - c| / (b + c) is scale-blind --
  b=1,c=0 and b=20,c=0 both score 1.
  `exact_sign_evidence_shadow=True` (default off =
  discordant-asymmetry exactly, needs it) scales
  the solo term by w = 1 - p, p = min(1, 2 x
  P(X <= min(b, c))), X ~ Binomial(b + c, 1/2)
  (exact two-sided sign test, log-sum stable).
  b=1,c=0 w 0 priced 0.0264; b=7,c=0 w 0.9844,
  shadow 0.7656, priced 0.1993; b=2,c=1 vs
  b=20,c=10 same asymmetry 1/3, w 0 vs 0.9013;
  alternating/joint/clean/all-known exact;
  monotone in b holding c. Wired through
  journal.credibility + senses_credibility.
  Example 128. Tests 1202 -> 1210.
- **Discordant asymmetry shadow** (run #127):
  marginal solo_shadow could not tell one-sided
  faulting from alternating solo faults (b = c).
  `discordant_asymmetry_shadow=True` (default off =
  one-sided exactly, needs it) tracks the exact
  unknown 2x2 and scales solo_shadow = max(b, c) /
  (u_exp + 2) x |b - c| / (b + c) (McNemar: the
  discordant split is a fair coin under symmetry).
  Pure b=7,c=0 priced 0.2024 exactly; alternating
  b=c=4 asymmetry/shadow 0, priced 0.1141 =
  unknown-pattern exactly; mixed b=6,c=1 asymmetry
  0.7143, shadow 0.4762, priced 0.127 (one-sided
  0.1508); joint/clean/all-known exact; monotone
  in b holding c. Wired through journal.credibility
  + senses_credibility. Example 127. Tests
  1194 -> 1202.
- **One-sided unknown shadow** (run #126):
  u_a x u_b priced only joint unknown faults; a
  sense faulting alone in the unknown band while
  its partner stays clean is discordant-pair
  evidence (McNemar: only discordant pairs carry
  differential information) priced at the flat
  prior. `one_sided_unknown_shadow=True` (default
  off = unknown-pattern exactly, needs it):
  solo_shadow = max(u_a, u_b) / (u_exp + 2) x
  partner-clean share, priced_unknown = max(0.1,
  unknown_rate, 0.5 x solo_shadow), floored at
  split, capped at stratified. Low-fault + 7
  unknown solo faults: solo_shadow 0.7778, priced
  0.2024, shrunk 0.1796, t capped 0.1, n_info
  1.0084, sep_eff 0.3352 (unknown-pattern alone
  priced 0.0579; joint equivalent 0.3968 -- solo
  half-weight, never joint); joint faults
  unchanged (clean share zero); clean +63 padding
  keeps floor exactly (priced 0.0915); monotone
  in solo pad (1/7/63 -> 0.0347/0.2024/0.4385);
  all-known exact; identical/no-known unchanged.
  Wired through journal.credibility +
  senses_credibility. Example 125. Tests
  1186 -> 1194.
- **Maintenance: share-check a whole folder** (2026-12-31):
  rescued stranded uncommitted work (`share_check_tree`,
  ~5h old in the shared tree while main moved 5 commits
  past it) into a clean worktree, hardened, and shipped.
  One verdict for a directory tree: every file magic-sniffed
  by `share_check`, symlinks named never followed (file and
  dir links escalate), hidden files included and flagged,
  `max_files` truncation escalates and can never leave the
  folder clean (symlink-dir entries now count toward the cap
  too). Wired through CLI and `senses_share_check`
  (`recursive=true`). Example 126. Tests 1176 -> 1186.
- **Unknown-pattern fault delta** (run #125):
  priced prior assumed the unknown pattern faults
  at flat 0.1, but its verdicts are observed --
  only difficulty is missing (shadow variable).
  `unknown_pattern_fault_delta=True` (default off
  = missingness-share exactly, needs it): priced
  unknown = max(0.1, u_a x u_b / u_exp /
  (u_exp + 2)), priced = (1-s) x pooled_known +
  s x priced_unknown, floored at split, capped at
  stratified. Low-fault + 7 unknown joint faults:
  unknown_rate 0.7778, priced 0.3968, shrunk
  0.3309, t capped 0.1, n_info 1.0084, sep_eff
  0.3352 (missingness-share alone priced 0.0579);
  clean +63 padding keeps floor exactly (priced
  0.0915); monotone in fault pad (1/7/63 ->
  0.0556/0.3968/0.8769); all-known exact;
  identical/no-known unchanged. Wired through
  journal.credibility + senses_credibility.
  Example 124. Tests 1169 -> 1176.
- **Missingness-share priced prior** (run #124):
  pooled_known is complete-case -- if unknown events
  are where the pair faults unobserved, exclusion
  biases it low and padding is free.
  `missingness_share_priced_prior=True` (default off
  = known-only exactly, needs it): pattern-mixture
  pricing, priced = (1-s) x pooled_known + s x 0.1
  prior, s = unknown/exposed, floored at split,
  capped at stratified. Low-fault + 63 unknown:
  s 0.8986, priced 0.0915, shrunk/t 0.0934
  (known-only stayed 0.0346), n_info 1.058,
  sep_eff 0.346, w 0.654; monotone in pad size
  (0/7/63/630 -> 0.0346/0.0673/0.0934/0.0993);
  all-known s=0 is known-only exactly;
  identical/no-known unchanged. Wired through
  journal.credibility + senses_credibility.
  Example 123. Tests 1162 -> 1169.
- **Known-only pooled rate** (run #123): padding
  still moved pooled_rate itself -- unknown clean
  events diluted it, so known-weighted shrunk still
  fell on padding alone. `known_only_pooled_rate=
  True` (default off = known-exposure exactly,
  needs it): pooled_known is the same expected-
  coincidence shrink over known-difficulty events
  only, unknown in neither numerator nor
  denominator, floored at split, capped at
  stratified. Low-fault + 63 pair-only clean
  events: known-weighted shrunk 0.0224, known-only
  shrunk 0.0346 -- the unpadded value exactly
  (pooled_known 0.0159, ov_n 7, n_info 1.8739,
  sep_eff 0.4837, w 0.5163); any pad size same
  shrunk; all-known fixtures match known-exposure
  exactly; identical/no-known unchanged. Wired
  through journal.credibility + senses_credibility.
  Example 122. Tests 1155 -> 1162.
- **Known-exposure shrink weight** (run #122):
  exposed counts unknown-difficulty events that say
  nothing about band separation, so a pair thick in
  unknown but thin in known earned shrink relief it
  never earned. `known_exposure_shrink_weight=True`
  (default off = shrunk-pooled exactly, needs it):
  pooled_shrunk = (ov_n x pooled + 2 x 0.1) /
  (ov_n + 2), ov_n the known-difficulty count,
  floored at split, capped at stratified. Low-fault
  + 63 pair-only clean events: exposure-weighted
  shrunk 0.003 -> t 0.02 floor, n_info 2.3166;
  known-weighted shrunk 0.0224, t 0.0224, n_info
  2.2305, sep_eff 0.5272 (ov_n 7 reported beside
  shrunk); 7-pad graded 0.0257; all-known fixtures
  match shrunk-pooled exactly; identical/no-known
  unchanged. Wired through journal.credibility +
  senses_credibility. Example 121. Tests 1148 ->
  1155.
- **Shrunk-pooled threshold** (run #121): pooled_rate
  from few exposed events is noisy, so a lucky-quiet
  thin journal earned full low-fault relief at face
  value (beta-binomial shrinkage: prior strength is
  pseudo-trials). `shrunk_pooled_threshold=True`
  (default off = pooled-relative exactly, needs it):
  pooled_shrunk = (exposed x pooled + 2 x 0.1) /
  (exposed + 2), t = min(0.1, max(0.02,
  pooled_shrunk)), floored at split, capped at
  stratified. Thin low-fault pooled 0.0159/7 exposed
  -> shrunk 0.0346, n_info 2.3166 -> 1.8739,
  sep_eff 0.5367 -> 0.4837, w 0.5163, raw 0.138
  (floor holds; absolute gave 1.0084/0.3352);
  borderline pooled 0.05 -> shrunk 0.06, n_info
  0.8965; thick low-fault x10 t 0.0311 (relief grows
  with exposure); hard/spread shrunk 0.11/0.18
  capped 0.1 unchanged; identical/no-known
  unchanged. Shrunk pooled reported beside threshold.
  Wired through journal.credibility +
  senses_credibility. Example 120. Tests 1141 ->
  1148.
- **Pooled-relative mass threshold** (run #120): the 0.1
  mass threshold is absolute, so a genuinely low-fault
  journal prices every separation weak forever even when
  band mass is normal for that journal (adaptive
  empirical-Bayes thresholding: the threshold adapts to
  the sparsity it judges). `pooled_relative_mass_
  threshold=True` (default off = rate-variance exactly,
  needs it): t = min(0.1, max(0.02, pooled_rate)),
  n_info = n_h x m/(m+t), floored at split, capped at
  stratified. Cap keeps normal/high-fault journals at
  0.1 exactly (never stricter than absolute); floor
  stops a near-zero pooled rate making a speck look
  full. Low-fault pooled 0.0159 -> t 0.02, n_info
  1.0084 -> 2.3166, sep_eff 0.3352 -> 0.5367, w
  0.6648 -> 0.4633, raw 0.1297 -> 0.1409 (floor
  holds); borderline pooled 0.05 -> t 0.05, n_info
  0.9713, sep_eff 0.1412; hard/spread capped 0.1
  unchanged; identical/all-borderline/no-known
  unchanged. Threshold reported beside n_info. Wired
  through journal.credibility + senses_credibility.
  Example 119. Tests 1134 -> 1141.
- **Maintenance: README footer counts** (2026-12-31): the
  footer repeated the headline counts but had drifted to
  1099 tests / 113 examples (real: 1134 / 118). The docs
  guard only checked the first claim (`re.search`); it now
  checks every count claim in the README and fails if they
  disagree with each other or with the repo.
- **Rate-variance-priced separation** (run #119): sep_eff
  priced event count, not fault mass -- sep=1 from rates
  0.01 vs 0 shrank exactly like 0.5 vs 0 (Fisher
  information 1/(p(1-p)): relative error explodes as
  p -> 0). `rate_variance_priced_separation=True`
  (default off = evidence exactly, needs it): n_info =
  n_h x m/(m+0.1), m = r_easy + r_hard, sep_eff = sep x
  n_info/(n_info+2), floored at split, capped at
  stratified. Separated crisp rates 0 vs 0.375 -> n_info
  3.1579 sep_eff 0.6122 w 0.3878 raw 1.2673 (floor holds
  1.5); borderline n_info 0.6854 sep_eff 0.1102 w 0.9449
  raw 0.4014 floored 0.425; spread sep 0.603 -> 0.3309
  w 0.7518 expected 1.596 -> 1.5965 toward pooled 1.6;
  identical/all-borderline/no-known unchanged. n_info
  reported beside n_h. Wired through journal.credibility
  + senses_credibility. Example 118. Tests 1127 -> 1134.
- **Evidence-weighted separation** (run #118): sep from thin
  bands is noisy -- one band clean by luck fakes sep=1 and
  fully protects kish from the pooled blend (empirical-Bayes
  shrinkage: small samples shrink more toward the pooled
  mean). `evidence_weighted_separation=True` (default off =
  separation exactly, needs it): sep_eff = sep x n_h/(n_h+2),
  n_h the harmonic mean of kish band n_eff (thinner band
  dominates), blend weight uses sep_eff, floored at split,
  capped at stratified. Separated crisp sep 1 n_eff 4/4 ->
  sep_eff 0.6667 w 0.3333 raw 1.3 (floor holds 1.5);
  borderline n_eff 5/1 -> n_h 1.6667 sep_eff 0.1963 w
  0.9019 raw 0.4025 floored 0.425; spread sep 0.603 ->
  0.3717 w 0.7212 expected 1.5935 -> 1.596 toward pooled
  1.6, rho 0.4044 -> 0.4043; identical/all-borderline/
  no-known unchanged. Effective sep + n_h reported. Wired
  through journal.credibility + senses_credibility.
  Example 117. Tests 1120 -> 1127.
- **Separation-weighted overlap** (run #117): overlap prices
  shared membership, not whether band rates differ -- crisp
  bands with identical rates earned full stratification,
  separated overlapping bands blended to pooled anyway
  (Cohen's h: raw rate gaps mislead near 0/1, so separation
  is relative). `separation_weighted_overlap=True` (default
  off = overlap exactly, needs it): sep = |r_easy - r_hard|
  / (r_easy + r_hard) on kish per-event band rates, blend
  weight w = 1 - (1-o) x sep replaces o, floored at split,
  capped at stratified. Identical crisp sep 0 w 1 raw pooled
  1.6 exactly (cap holds 1.3333); separated crisp sep 1 w 0
  kish 1.5 stands; spread sep 0.603 w 0.5478 expected
  1.5893 -> 1.5935 toward pooled 1.6, rho 0.4047 -> 0.4044;
  unknown difficulty untouched. Separation + weight reported.
  Wired through journal.credibility + senses_credibility.
  Example 116. Tests 1113 -> 1120.
- **Band-overlap blend** (run #116): when most known events
  sit near the easy/hard edge the bands are near-copies and
  stratification carries little information (overlap of two
  distributions is the sum of pointwise minima, 0 disjoint
  to 1 identical). `band_overlap_blend=True` (default off =
  kish exactly, needs it): o = 2 x mean(min(w,1-w)) over
  known-difficulty events, raw = (1-o) x kish + o x pooled,
  floored at split expected, capped at stratified (cap never
  below the floor). Borderline o 0.5 raw 0.4125 floored to
  split 0.425; spread faults o 0.25 kish 1.5857 blends to
  1.5893 toward pooled 1.6, rho 0.4049 -> 0.4047; crisp
  o 0 untouched, all-borderline o 1 raw is pooled exactly.
  Coefficient + raw/pooled expected reported. Wired through
  journal.credibility + senses_credibility. Example 115.
  Tests 1106 -> 1113.
- **Kish-deflated band shrink** (run #115): soft bands
  shrink on fractional exposed, but eight half-events are
  weaker evidence than four wholes at the same exposed 4
  (Kish effective sample size prices unequal weights; here
  halves are perfect co-members, so deflate by co-membership
  mass). `kish_deflated_band_shrink=True` (default off =
  split exactly, needs it): per-band n_eff = exposed -
  sum share(1-share) drives the thin-band (< 2) pooled
  fallback and shrink n_eff/(n_eff+2); dilution correction
  on top capped at stratified, floored at split expected.
  Borderline: easy n_eff 5 band 0.119, hard n_eff 1 thin
  pooled 0.1 (soft 0.25), raw kish 0.269 floored to split
  0.425; all-borderline both bands thin, pooled exactly
  stratified 0.6667; crisp/unknown split exactly. Band
  n_eff + raw expected reported. Wired through
  journal.credibility + senses_credibility. Example 114.
  Tests 1099 -> 1106.
- **Interference-weighted recency** (run #114): the
  prime-recency gradient counted turns, but lag in the
  priming literature is intervening material -- an
  unrelated intervening item disrupts priming, and the
  effect is semantic, not passage of time (Deacon et
  al. 2004 intervening-item paradigm; Masson 1988).
  `soft_probe_repair_offer_overlap_prime_interference=True`
  (default off = prime-recency exactly, needs it)
  prices effective distance
  d_eff = d + intervening_words/20 capped at d+1, so
  interference never crosses the next integer's price,
  multiplier 1 - 0.5**d_eff, intervening words (turns
  strictly between prime and offer) reported beside
  the distances. d=1 has no intervening turn and is
  recency exactly (f_w 0.143, interference 0); d=2
  with 1 intervening word f_w 0.202, with 20 words
  the cap f_w 0.226 (the d=3 price, distance still
  2), 100 words capped the same; uniform cancels, no
  prime is rarity exactly. Wired through next_context
  + senses_context_carry. Example 113.
  Tests 1092 -> 1099.
- **Split-dilution correction** (run #113): soft band
  splitting dilutes each band's product term, so soft
  expected dips below both crisp endpoints at the
  borderline (0.375 < easy 0.4 < hard 0.6667) -- an
  interpolation outside the interval it interpolates.
  The same evidence counted in two bands is perfectly
  correlated, not independent (partial-membership models:
  fractional membership is not two fractional
  observations). `split_dilution_correction=True`
  (default off = soft exactly, needs it) adds the
  co-membership covariance term, sum over
  known-difficulty events of w(1-w) x pooled per-event
  rate, capped so corrected expected never exceeds the
  stratified expected -- never more relief than
  stratified, never less than soft. Borderline:
  +4 x 0.25 x 0.05 = +0.05, expected 0.425 between the
  endpoints, rho 0.415; crossing the edge is monotone
  (0.4 -> 0.425 -> 0.6667) instead of dipping;
  all-borderline lands exactly on stratified (0.6667,
  correction 0.1667); far from the edge and unknown
  difficulty are soft exactly, correction 0. Correction
  and entropy reported beside the soft bank; wired
  through journal.credibility + senses_credibility.
  Example 112. Tests 1085 -> 1092.
- **Prime-recency gradient** (run #112): priming was
  binary one-turn-back, but the lexical boost decays
  with lag while abstract priming persists (Branigan
  et al. 2008: lexical enhancement is short-lived,
  priming itself long-lived; Rodd et al. 2016:
  word-meaning priming decays very rapidly), so a token
  two or three turns back is primed weaker, not
  unprimed, and the old cliff repriced discontinuously
  as turns slid. `soft_probe_repair_offer_overlap_prime_recency=True`
  (default off = priming exactly, needs it) weights a
  candidate token last seen d turns before the offer by
  1 - 0.5**d over a bounded 4-turn lookback, nearest
  occurrence only so repeated priming cannot stack
  below the d=1 floor, distances reported beside the
  primed list. Car primed and repeated: d=1 f_w 0.143
  collects 0.018 (priming exactly), d=2 f_w 0.2
  collects 0.017, d=3 f_w 0.226, d=4 f_w 0.238, past
  the window rarity alone (0.25); uniform distance
  cancels, no prime is rarity exactly, full confirms
  and zero expires uncharged. Wired through
  next_context + senses_context_carry. Example 111.
  Tests 1078 -> 1085.
- **Soft band membership** (run #111): the stratified
  1/3 difficulty edge was a cliff -- one bystander
  verdict flipped an event easy/hard and repriced the
  pair discontinuously, though d=0.32 is far more like
  d=0.34 than like d=0. Crisp bins are discontinuous
  estimators; fuzzy membership (Zadeh 1965) replaces
  the binary partition with degrees summing to 1.
  `soft_band_membership=True` (default off = stratified
  exactly, needs it): easy membership 1 at d<=1/6
  falling linearly to 0 at d>=1/2 (50/50 at the old
  edge), band exposed/refuted accumulate fractionally,
  per-band expected/shrink on effective exposed, thin
  fractional bands (<2) at the pooled rate, unknown
  difficulty unchanged, mean normalized membership
  entropy reported. Far from the edge: stratified
  exactly (easy faults expected 1.3333 rho 0.3636,
  hard faults 1.5 rho 0.3556, entropy 0). Borderline
  double faults at d=1/3 split 50/50: expected 0.375
  (easy 0.125 + hard 0.25) vs crisp-hard 0.6667, rho
  0.4183 vs 0.4, entropy 0.5 -- splitting dilutes both
  bands' base rates, so a label flip never forgives.
  Wired through journal.credibility + senses_credibility.
  Example 110. Tests 1071 -> 1078.
- **Priming-echo discount** (run #110): rarity counted all
  prior turns equally, but a candidate token in the turn
  immediately before the offer was just primed -- speakers
  re-use a partner's recent words largely automatically
  (Pickering & Garrod 2004 interactive alignment; Branigan
  et al. 2011 lexical alignment, stronger toward a supposed
  computer), so repeating it may echo the prime, not accept
  the guess. `soft_probe_repair_offer_overlap_priming=True`
  (default off = rarity exactly, needs it) halves such
  tokens' rarity weight before the half-candidate cap,
  one turn back, lookup only; never zeroes a token, a
  uniformly primed candidate cancels out, no prime is
  rarity exactly. Car primed and repeated: f_w 0.143 vs
  rarity-only 0.25, collects 0.018; unprimed red repeated
  under the same prime: f_w 0.429, collects 0.012; all
  primed f_w = f = 1/3; full confirms, zero expires
  uncharged. Entries report
  `bank_probe_repair_offer_primed` beside f_w; wired
  through next_context + senses_context_carry.
  Example 109. Tests 1064 -> 1071.
- **Difficulty-stratified baseline** (run #109): pooled
  base rates mix easy and hard shared events -- pooled
  rates are weighted averages over case mix (Simpson's
  paradox), so a pair refuted often on hard events carried
  an inflated pooled expectation that forgave double
  faults on easy events, where nobody else failed.
  `difficulty_stratified_baseline=True` (default off =
  pooled baseline exactly, needs it) sums expected
  coincidence per difficulty band: fraction of OTHER
  exposed sources refuted at that timestamp
  (leave-pair-out, so a pair cannot label its own fault
  hard; easy <1/3, hard >=1/3), each band shrunk
  exposed/(exposed+2); bands with <2 exposed events and
  unknown-difficulty events contribute the pooled
  per-event rate. Double faults on easy events (single
  faults on hard): expected 1.3333 vs 1.6 pooled, rho
  0.3636 vs 0.3509, taxed harder; every refutation on
  hard events: expected 1.5 vs 0.9 pooled, rho 0.3556 vs
  0.3865, forgiven; flaky pair full relief within bands
  (expected 2.0, rho 0.3333); faults-only falls back to
  pooled exactly. Entries report
  `difficulty_stratified_banked` / `_weights` / `_rho` /
  `_n_eff` / `_expected` / `_bands`; wired through
  journal.credibility + senses_credibility.
  Example 108. Tests 1057 -> 1064.
- **Rarity-weighted overlap** (run #108): overlap
  settlement counted candidate tokens equally, but a
  common repeat could be chance while a rare repeat
  cannot (IDF insight: rare terms are discriminative).
  `soft_probe_repair_offer_overlap_rarity=True` (default
  off = overlap exactly, needs it) weights each candidate
  token w = 1/(1+count in prior turns only), capped at
  half the candidate weight, settlement splits by f_w.
  Car common in prior turns and repeated: f_w 0.091,
  collects 0.019; rare red repeated: f_w 0.455, collects
  0.011; young history f_w = f; one rare token capped at
  f_w 0.5; full confirms, zero expires uncharged.
  Entries report
  `bank_probe_repair_offer_overlap_weighted` beside f;
  wired through next_context + senses_context_carry.
  Example 107. Tests 1050 -> 1057.
- **Private security reporting** (maintenance 2026-12-31):
  SUPPORT.md told reporters not to open a public issue and to
  follow SECURITY.md, but SECURITY.md itself said to report via
  GitHub issues -- while private vulnerability reporting was
  already enabled on the repo. SECURITY.md now names supported
  versions (0.12.x / main), routes reports to the private
  advisory form, and says what a report needs; a docs guard
  keeps the two files from contradicting each other again.
  Tests 1049 -> 1050.
- **Expected-coincidence baseline** (run #107): clawback
  charged every double fault, but coincidence is expected
  under independence at the pair's own refutation base
  rates -- Eckhardt & Lee (1985) modelled coincident
  errors arising from variation in input difficulty, so
  some shared failure is arithmetic, not correlation.
  `expected_coincidence_baseline=True` (default off =
  clawback exactly, needs it) charges only excess:
  expected = refuted_a x refuted_b / exposed over verified
  outcome events both witnesses were exposed to, shrunk
  exposed/(exposed+2), clawback = max(0, faults -
  expected), fractional dissent allowed, as-of only.
  Bloc x4 + 4 splits + 2 double faults in 8 shared
  events: flaky pair (each refuted 4/8, expected 1.6)
  rho 0.3509 / weight 0.5536, reliable pair (expected
  0.4) rho 0.4167 / 0.5467, clawback charged both rho
  0.4444; faults-only exposure still charges (shrink).
  Entries report `expected_coincidence_banked` /
  `_weights` / `_rho` / `_n_eff` / `_expected`; wired
  through journal.credibility + senses_credibility.
  Example 106. Tests 1042 -> 1049.
- **Candidate-overlap weighted settlement** (run #106):
  offer confirmation was binary -- one exact candidate
  token forfeited the whole escrow -- but acceptance
  evidence is graded (Roque & Traum 2008: degrees of
  grounding, evidence of understanding comes in degrees).
  `soft_probe_repair_offer_overlap=True` (default off =
  offer ledger exactly, needs it) splits settlement by
  overlap fraction f of candidate content tokens
  repeated by the genuine uptake turn (exact tokens,
  stopwords excluded, lookup only): f of the held
  escrow forfeited, (1-f) collected as a charge on the
  uptake turn, applied after any credit halving and
  never above the held escrow. Half overlap collects
  0.01, 1-of-3 collects 0.014, 2-of-3 collects 0.007;
  full overlap confirms and zero overlap expires
  uncharged exactly as before -- no evidence is not
  failed evidence, only partial evidence bills the
  remainder; next-initiator collection unchanged.
  Entries report settlement "partial" +
  `bank_probe_repair_offer_overlap`; wired through
  next_context + senses_context_carry. Example 105.
  Tests 1035 -> 1042.
- **Double-fault clawback** (run #105): dissent relief
  counted splits, but Kuncheva & Whitaker's double-fault
  measure is the dark twin -- a pair that splits
  theatrically yet fails together has proven shared
  failure, not independence (Knight & Leveson 1986: 27
  independently developed versions failed together far
  more often than independence predicts).
  `double_fault_clawback=True` (default off =
  dissent-proven exactly, needs it) escrows relief
  against shared failure: each journaled double fault --
  both witnesses refuted by verified outcomes at the
  same timestamp, one verified event -- claws back one
  dissent credit before the rho discount
  (dissent_eff = max(0, dissent - faults)), as-of the
  pricing session, never retroactive; unverified
  disagreement is never a fault, refutations at
  different timestamps prove nothing. Bloc x4 + 4
  splits: 0 faults rho 0.3333 / weight 0.5556, 2 faults
  rho 0.4444 / 0.5439, 4+ faults restore the ceiling
  0.6667 / 0.5238 exactly, never above it. Entries report
  `double_fault_banked` / `_weights` / `_rho` / `_n_eff`
  / `_faults`; wired through journal.credibility +
  senses_credibility. Example 104. Tests 1028 -> 1035.
- **Restricted-offer confirmation ledger** (run #104): the
  most specific repair initiator is a candidate
  understanding ("you mean the red car?") -- it risks a
  guess and invites confirmation, so charging it like a
  category request punishes the most helpful move (Clark &
  Brennan 1991: a contribution completes only when
  acceptance evidence arrives; an offer is presentation
  and acceptance-evidence in one).
  `soft_probe_repair_offer=True` (default off = repair
  trajectory exactly, needs it; fixed "you mean" / "do
  you mean" prefix only, lookup, never inferred intent)
  charges the open rate now (0.021) and holds the
  difference to the category rate in escrow. Uptake
  settles it: a genuine turn sharing an exact token with
  the candidate confirms it -- escrow forfeited, never
  charged; a following initiator collects the escrow at
  its slope-adjusted multiplier (huh? next: 0.083 total
  at falling x2); a continuer is no evidence either way;
  no uptake expires it uncharged -- silence is never
  billed; a second offer collects the first and holds
  its own. Entries report grade "offer" +
  `bank_probe_repair_offer_escrow` / `_settlement` /
  `_settled`; wired through next_context +
  senses_context_carry. Example 103. Tests 1019 -> 1028.
- **Dissent-proven independence** (run #103): the correlation
  ceiling read only agreement co-presence, but a witness pair
  that has publicly disagreed has proven it can err
  differently -- disagreement, not separate attendance, is
  the diversity evidence (Kuncheva & Whitaker 2003; Yule's Q
  near zero for independent errors, +1 for a bloc).
  `dissent_proven_independence=True` (default off =
  correlation ceiling exactly, needs it) discounts each
  witness pair's rho by agree/(agree+dissent), dissent from
  journaled conflict co-occurrences between the witnesses.
  Bloc x4 never splitting keeps rho 0.6667 / weight 0.5238
  to the digit; 4 splits earn rho 0.3333, n_eff 1.5, weight
  0.5556; 12 splits rho 0.1667, weight 0.5758 -- discount-only,
  never above witness-diversity 0.6, relief priced as-of and
  never retroactive, staged splits debit both sides'
  conflict tally. Entries report `dissent_proven_banked` +
  weights/rho/n_eff/dissent; wired through journal.credibility
  + senses_credibility. Example 102. Tests 1012 -> 1019.
- **Repair trajectory slope** (run #102): escalation priced
  streak length only, but a repair sequence has a direction --
  huh? -> who? (rising specificity) is cooperative narrowing,
  who? -> huh? (falling) is trouble widening past the located
  slot, the repair itself failed.
  `soft_probe_repair_trajectory=True` (default off = repair
  escalation exactly, needs it) keeps the multiplier on
  rising/flat steps, jumps one escalation step (x1.5 -> x2,
  capped) on falling, and pins x2 when a correction sits on
  either side of the step; slope is grade-rank lookup only
  (open < category < correction), never inferred intent, never
  below the escalation price. Rising charges 0.062 at x1.5,
  falling 0.042 at x2 (vs 0.031 escalation-only), flat 0.031,
  huh? -> uh-uh 0.09 actual at x2. A continuer preserves the
  last grade, a genuine turn or probe close clears it.
  Entries report `bank_probe_repair_slope` beside the adjusted
  multiplier; wired through next_context +
  senses_context_carry. Example 101. Tests 1005 -> 1012.
- **Maintenance** (2026-12-30): `server.json` version guard --
  the MCP Registry draft carries the version twice (top level
  and `packages[0]`) and neither was checked, so a bump could
  publish a registry entry pointing at a release that does
  not exist. Docs-consistency now guards both against
  `__version__`, plus the registry name/repository identity.
  Tests 1004 -> 1005.
- **Correlation ceiling** (run #101): witness diversity decays
  repeats of one label, but distinct labels that always show
  up together, agreeing, are one witness wearing many hats --
  Kish's design effect caps a correlated bloc's effective
  size at 1/rho however many labels it recruits.
  `correlation_ceiling=True` (default off = witness
  diversity exactly, needs it) estimates each source's
  witness-pair correlation from the journal itself (Jaccard
  overlap of witnessed corroborated sessions, shrunk toward
  0 by union/(union+2) so a young journal prices as today)
  and scales corroborated substance by n_eff/n,
  n_eff = n/(1+(n-1)rho), floored at the solo rate per
  corroborated session; contradicted/solo substance pass
  through, rho never comes from labels or modality alone.
  Bloc x4 weighs 0.5238 (rho 0.6667, n_eff 1.2 of 2 labels,
  vs witness 0.6); bloc x20 hits the ceiling (rho 0.9091,
  n_eff 1.0476, floored weight 0.75); varied and alternating
  witnesses price at rho 0 and pay full. Entries report
  `correlation_ceiling_banked` + `correlation_ceiling_weights`
  + `correlation_ceiling_rho` + `correlation_ceiling_n_eff`;
  wired through journal.credibility + senses_credibility.
  Example 100. Tests 997 -> 1004.
- **Repair escalation memory** (run #100): repair grades were
  priced per turn in isolation, but a second initiator after an
  unanswered first says the trouble survived a repair attempt --
  multiple-repair sequences escalate in specificity (Griffiths
  et al. 2015). `soft_probe_repair_escalation=True` (default
  off = repair grading exactly, needs it) charges consecutive
  graded initiators inside one open probe grade x
  min(2, 1 + 0.5*(n-1)): huh? pays 0.021, then 0.031, then
  0.042 and holds; who? reaches the full correction rate on
  its second (0.062); uh-uh stacks into the 0.25 flap cap
  with the amount actually added reported. A continuer between
  initiators neither resets nor escalates; a genuine
  workload-bearing turn or probe close resets the streak;
  never outside an open probe. Entries report
  `bank_probe_repair_streak` + `bank_probe_repair_multiplier`;
  wired through next_context + senses_context_carry.
  Example 99. Tests 990 -> 997.
- **Witness diversity** (run #99): corroborated substance paid
  1.0 whoever the witness was, so a sockpuppet pair
  corroborating each other 20 times manufactured full substance
  for both. Dependent witnesses inflate confidence above its
  warranted value (Bovens & Hartmann 2003; Kish's design effect
  for correlated observations). `witness_diversity=True`
  (default off = seeded standing exactly, needs
  `seeded_standing`) splits a corroborated session's substance
  across its distinct-modality witnesses and decays each slice
  by that witness's repeat count: first corroboration beside a
  witness x1, second x0.5, then floored at the solo rate x0.25
  so a genuine two-sense rig still progresses, never below
  presence. Contradicted (0.5) and solo/untested (0.25)
  substance are unchanged; substance earned beside the
  candidate is excluded as-of the session. Same-witness x20
  now weighs 0.7778, banks 0.9359 and stalls instead of
  clearing at 1.0987; varied witnesses pay full (0.913); 20
  same-witness sessions buy the weight of 6 varied ones.
  Entries report `witness_diversity_banked` +
  `witness_diversity_weights`; wired through
  journal.credibility + senses_credibility. Example 98.
  Tests 982 -> 990.
- **Repair grading** (run #98): the correction charge was
  binary, but repair initiators are graded by specificity --
  Dingemanse et al.: open huh?, restricted who?/when?,
  restricted offer, ~92% of initiations cross-linguistically.
  `soft_probe_repair_grading=True` (default off = correction
  charge exactly, needs it) charges an open-class initiator
  during an open probe a third of the correction charge
  (0.021 -- huh? may be hearing trouble, floor stays small),
  category-specific two thirds (0.042, it locates the slot),
  correction the full 0.062. Open/category escrow at half
  like fillers and stall at 0.234; continuers and ambiguous
  yeah/okay charge nothing and cross at 0.252. Lookup only,
  never inferred intent; entries report
  `bank_probe_repair_grade`; wired through next_context +
  senses_context_carry. Example 97. Tests 975 -> 982.
- **Seeded standing** (run #97): partner standing could be
  pre-seeded -- 20 solo appearances made a sockpuppet read
  "established" (weight 0.913) at zero risk. Presence is cheap
  talk; costly signalling (Zahavi 1975, Spence 1973) says a
  signal only separates types when faking it costs more than
  earning it. `seeded_standing=True` (default off = partner
  standing exactly, needs `partner_standing`) weights each
  independent prior session by substance: distinct-modality
  corroboration 1.0, a contradicted session 0.5 (survived
  scrutiny is evidence; contradiction caps that session even
  beside a corroboration), solo/untested presence 0.25, with
  the standing formula unchanged on the weighted count.
  Solo-seeded partners now weigh 0.75, bank 0.9025 and stall
  instead of clearing at 1.0987; seeding the same weight
  costs 4x the sessions (20 solo = 5 corroborated);
  corroborated history pays in full and the 1/3 floor keeps a
  genuinely new partner progressing. Entries report
  `seeded_standing_banked` + `seeded_standing_weights`; wired
  through journal.credibility + senses_credibility.
  Example 96. Tests 968 -> 975.

## 0.12.0 — 2026-12-30
- **Unified share gate** (`share_check` / `senses_share_check` /
  `share-check` CLI): every container mirror answered "may I share
  this?" behind its own command, so the caller had to know the
  format before asking -- backwards, since the dangerous files are
  the ones whose name lies. Now one entry point sniffs the magic
  bytes (never the extension), routes to the matching zero-model
  census (image/audio/video/ZIP/TAR/SQLite/font/7z/RAR/ISO/ELF/
  PE/Mach-O/Debian/document; OOXML/APK/JAR ZIP subtypes and
  MP4-family audio brands classified by content), and normalises
  every mirror's `share_gate` into one verdict: `clean_to_share`,
  `share_with_note`, `inspect_before_sharing`,
  `do_not_share_as_is`, `unknown_inspect_first`. A lying extension
  (ELF named photo.jpg) escalates to at least inspect and is named
  in `reasons`; unknown and empty files are never clean; plain
  text is share-with-note because the census cannot judge content;
  severe document issues (macros, zip-bomb shape, launch actions)
  are do-not-share. `share-check --brief dist/*` prints one line
  per file and exits 1 when anything is not clean/share-with-note,
  so the gate drops into CI. Full presence-only census nested in
  `facts`; nothing extracted, executed or decoded. Example 95.
  Tests 954 -> 968, MCP tools 47 -> 48.
- **Correction charge** (run #96): a correction during an open
  probe only lost its escrow (run #94), treating positive
  evidence the probed tail is wrong the same as silence.
  Conversation analysis calls it other-initiated repair: it
  suspends the sequence and demands a fix, it is not a
  continuer. `soft_probe_correction_charge=True` (default off
  = escrow content gate exactly, needs
  `soft_probe_escrow_content_gate`) also adds 0.0625 (a
  quarter of the 0.25 cap) to the cause-tagged probe
  component of the flap score, applied after any halving so
  a receipt cannot erase it in the step that heard it;
  repeated corrections stack to the cap (actual added
  0.062, 0.052, 0.033, ... as headroom shrinks).
  Continuers, fillers, ambiguous/unknown tokens and
  corrections outside an open probe charge nothing --
  ordinary disagreement is not an offence -- and genuine
  turns after a correction still earn credit (0.283).
  Entries report `bank_probe_correction_charge`; wired
  through next_context + senses_context_carry (+schema).
  Example 94. Tests 947 -> 954.
- **Partner standing** (run #95): partner-diversity could be
  defeated by rotating fresh sockpuppet partners -- each new
  label paid the full first-session rate (cheap identities are
  the Sybil hole, Douceur 2002; graph reputation weights
  endorsements by the endorser's own standing).
  `partner_standing=True` (default off = diversity exactly,
  needs `partner_diversity`) also multiplies each partner
  slice by `(independent + 1) / (independent + 3)`, where
  independent is the partner's journal sessions before that
  session excluding co-presence with the candidate: a fresh
  label corroborates at 1/3 (floored, never zero -- three
  rotating sockpuppets bank 0.4105 vs diversity 1.2314 and
  stall), established partners (20 independent sessions,
  weight 0.913) bank 1.1244 and clear it, and history earned
  beside the candidate or after the fact launders nothing.
  Entries report `partner_standing_banked` +
  `partner_standing_weights`; wired through
  journal.credibility + senses_credibility. Example 93.
  Tests 940 -> 947.
- **Escrow content gate** (run #94): escrowed drain forgave any
  trivial turn the next genuine turn redeemed, including a
  correction. `soft_probe_escrow_content_gate=True` (default
  off = escrow exactly, needs `soft_probe_escrow`) prices the
  escrow by the trivial turn's own text, lookup only: pure
  continuers (mm-hmm, uh-huh) escrow in full (0.053 held,
  0.044 returned, crosses at 0.252), negative/correction
  tokens (uh-uh, nuh-uh, mm-mm, no) drain permanently with
  no escrow (stalls at 0.216, exactly the draining outcome)
  -- a correction is evidence about the probe, not reception
  feedback -- hesitation fillers (uh, um) escrow at half
  (0.026 held, 0.022 returned), and ambiguous yeah/okay/right
  plus anything unrecognised escrow in full as `unknown`:
  never punish what we cannot classify. Entries report
  `bank_probe_escrow_gate` on draining turns; wired through
  next_context + senses_context_carry (+schema). Example 92.
  Tests 933 -> 940.
- **Partner-diversity forgiveness** (run #93): banked unique
  proof could be farmed by one friendly weak partner -- a
  0.5-confidence accomplice makes the candidate's unique credit
  large every session, so a relabel + sockpuppet pair
  manufactured forgiveness (agreement among correlated reviewers
  is the silent false-positive of multi-judge ratification).
  `partner_diversity=True` (default off = raw bank exactly,
  needs `inheritance_forgiveness`) splits each session's banked
  credit across its corroborating partner sources and weights
  by partner history in chronological order: first session with
  a partner pays full, repeats decay x0.5 each, a new partner
  restores the full rate, and no single partner contributes
  more than half (0.5 banked). One accomplice x3/x6 stalls at
  exactly 0.5 forgiven (raw bank 1.2314/2.3804); three varied
  partners bank the full 1.2314 and clear it; mixed
  yolo/yolo/detr banks 0.92. Entries report
  `partner_diversity_banked` + `forgiveness_partners` beside
  the raw bank; wired through journal.credibility +
  senses_credibility. Example 91.
  Tests 926 -> 933.
- **Escrowed drain** (run #92): draining allowance punished a
  trivial turn between genuine ones like padding, but in real
  speech that is often a backchannel -- a continuer that does
  not claim the floor. `soft_probe_escrow=True` (default off =
  draining rule exactly, needs `soft_probe_drain`) holds the
  drained amount for exactly one evaluated turn: a genuine
  next turn (workload above the allowance) gets it back
  decayed by the gap (0.053 held, 0.044 returned, alternating
  genuine/trivial crosses at 0.252 exactly as with no drain),
  a trivial or at-allowance next turn forfeits it and the new
  drain applies on top, so sustained padding still floors the
  ledger. Returns at most once per drain, never above the
  amount drained, dies with the ledger. Entries report
  `bank_probe_escrow`, `bank_probe_escrow_returned` and
  `bank_probe_escrow_forfeited`; wired through next_context +
  senses_context_carry (+schema). Example 90.
  Tests 919 -> 926.
- **Inheritance forgiveness** (run #91): the whitewash guard's
  inherited penalty was static until a verified outcome exempted
  the candidate outright -- a genuinely fixed relabel paid the
  full probation however well it performed. Probation systems
  let the newcomer earn out under scrutiny (slow to gain, fast
  to lose), so `inheritance_forgiveness=True` (default off =
  static penalty exactly, needs `whitewash_guard`) banks the
  candidate's own leave-one-sense-out unique credit per session
  (capped, decayed, tracked with or without `unique_proof`)
  and forgives the inherited penalty linearly: 1.0 banked
  clears it. Two genuine sessions bank 0.8304 and lift
  new-ocr 0.9318 -> 0.9884; echo sessions beside a 0.99 partner
  agree MORE yet bank 0.0166 and stay at 0.9329 -- the fee is
  paid in proof, not volume. Fully forgiven keeps its own
  discount, standing `inheritance_forgiven`, still reported;
  forgiveness never boosts past the candidate's own record.
  Wired through journal.credibility + senses_credibility
  (+validation). Example 89. Tests 912 -> 919.
- **Draining allowance** (run #90): allowance-discounted
  receipts made a trivial turn add exactly zero, but banked
  genuine receipts survived it -- padding genuine turns with
  trivial ones cost only time. `soft_probe_drain=True`
  (default off = allowance rule exactly, needs
  `soft_probe_allowance` above 0) is true CUSUM recursion
  S=max(0,S+z-k): the increment is signed
  (workload-k)/(1-k), a trivial turn drains k/(1-k)
  (0.053 at k=0.05), the ledger floors at 0 so padding is
  never debt, and one trivial turn can never void a
  near-full ledger while sustained padding eats it
  (genuine/trivial/genuine/genuine crosses at 0.252
  without drain, stalls at 0.216 with it). Only the probed
  speaker's own solid turns reach the ledger. Entries
  report signed `bank_probe_receipt_added` and
  `bank_probe_receipt_drained`; wired through next_context
  + senses_context_carry (+schema). Example 88.
  Tests 905 -> 912.
- **Whitewashing fingerprint** (run #89): credibility is keyed by
  source label and cold start is a neutral 1.0, so a discounted
  source renamed overnight laundered its record (the whitewashing
  attack). `whitewash_guard=True` (default off = old report
  exactly) fingerprints each source from the journal -- modalities,
  mean confidence, claim labels, conflict partners -- and a label
  appearing within 30 days after a discounted predecessor
  (>=3 sessions) vanished, matching on modality plus another axis
  (confidence within 0.05, label Jaccard >= 0.5, shared conflict
  partner), inherits half the predecessor's penalty, reported as
  `inherited_discount_from` + `fingerprint_axes`, never silent.
  A genuinely different model, a concurrent label, a stale
  predecessor or verified ground truth starts clean. Wired
  through journal.credibility + senses_credibility (+validation).
  Example 87. Tests 897 -> 905.
- **Allowance-discounted receipts** (run #88): cumulative probe
  receipts summed workload fractions, so twelve 0.05-workload
  turns crossed the quarter floor though each exercised almost
  nothing -- the floor was farmable by slicing. CUSUM's
  reference value k is the fix, and `soft_probe_allowance`
  (default 0.0 = plain cumulative sum exactly, validated
  [0, 0.25), needs `soft_probe_cumulative`) applies it: each
  receipt adds max(0, workload-k)/(1-k), so a turn at or below
  k contributes exactly zero even in bulk, genuine 0.15 turns
  still accumulate (0.105 each at k=0.05, three cross where
  two no longer do), and the normalisation keeps a
  full-workload turn worth exactly 1.0 with no jump at the
  quarter floor. Entries report `bank_probe_receipt_added`;
  wired through next_context + senses_context_carry (+schema).
  Example 86. Tests 891 -> 897.
- **Registry handshake rehearsal** (run #87): the MCP Registry
  listing waits on PyPI, but its failure modes do not. A draft
  `server.json` (schema 2025-12-11, `io.github.badrafinds/
  siraj-senses`, pypi/stdio/uvx, positional `mcp`) now sits in
  the repo, and `siraj_senses.handshake` locks it to the package
  in CI: description under the registry's 100-character ceiling,
  version identical in server.json, pyproject and `__version__`,
  and the `mcp-name:` ownership marker present in the README the
  PyPI package will carry. `rehearse_registry_handshake` spawns
  the real stdio server as an indexer would -- initialize,
  notifications/initialized, tools/list -- and asserts protocol
  echo, server identity and a description + object inputSchema
  on all 47 tools. Mutation-checked: version drift, a 101-char
  description, a dropped `mcp` argument and a stripped marker
  each fail. Reports carry `published: False`: a green rehearsal
  is never dressed up as a listing. Example 85. Tests 884 -> 891.
- **Executable proof table** (run #86): the first-screen gate
  proved each README proof row *has* a check; now CI runs the
  checks. `siraj_senses.proof` extracts the backticked commands
  from the proof table and classifies each against a fixed
  allowlist -- `cli demo|doctor|tools` run now with no shell
  (exit code, and for tools the printed count against the row's
  claim, must agree), the unittest command is reported as
  suite-verified rather than executed inside itself, and
  anything else (shell metacharacters, extra flags, other
  programs) is rejected, so a new proof command extends the
  allowlist in review instead of being smuggled in prose.
  Mutation-checked: inflating the claimed tool count by one
  fails verification. Example 84. Tests 877 -> 884.
- **No reputation without unique proof** (run #85): default
  journal credibility paid every agreeing source the full claim
  score, so an echo pair banked 9.8 agreements each over 10
  sessions for claims either alone nearly proved -- reputation
  farmed from the shared pool, the collusion hole EigenTrust-
  style mutual endorsement has. `unique_proof=True` on
  credibility_from_sessions / journal.credibility /
  senses_credibility (default off = old payments exactly) pays
  agreement credit only in leave-one-sense-out unique credit
  (shared pool earns nothing; sources sharing a modality split
  it, total conserved) and debits conflicts by Shapley share of
  severity (total conserved at severity): praise needs unique
  proof, blame needs only your share. Verified outcomes are
  ground truth and still pay in full. Same 10 sessions now bank
  1.8 / 0.8. Example 83. Tests 871 -> 877.
- **Cumulative probe receipts** (run #84): the quarter-
  workload floor was a cliff -- repeated 0.15-workload
  solid probe turns earned nothing forever while one
  0.25 turn earned, though the repeated turns exercised
  more. `soft_probe_cumulative=True` (needs
  `soft_probe_workload`; default off is the cliff
  exactly) sums workload fractions in a per-speaker
  ledger decayed at half-life return-window/2
  (CUSUM-style: small persistent evidence accumulates,
  stale evidence does not), pays credit scaled to the
  decayed sum capped at 1.0 once it crosses the floor,
  and voids the ledger on a probe re-open or poisoned
  turn. Entries report `bank_probe_receipts`. Example
  82. Tests 865 -> 871.
- **Warnings-as-errors CI** (maintenance): the suite emitted
  one `UserWarning: Duplicate name: 'a.txt'` on every run --
  the duplicate-entry fixture in `test_document_facts` writing
  its intentional duplicate. That test now expects the warning
  explicitly, and the dependency-free CI matrix runs
  `python -W error`, so a new warning from our own code
  (deprecation, resource, duplicate) fails CI instead of
  scrolling past. The documents job stays plain: third-party
  warnings there are not ours to gate on. Tests unchanged (865).
- **First-screen CI gate** (run #83): the README funnel is
  now a tested surface. Six docs-consistency tests fail CI
  if the hero/promise leave the first six lines, the proof
  table or cannot-do block sink below the quickstart, a
  proof row loses its check command/file, headline counts
  leave the first 30 lines, the first bash block sinks
  below line 41 or stops running the demo, or hype words
  creep back in. No new dependency -- docs-as-code linters
  (Vale/markdownlint) check prose and structure, not
  whether proof sits above the door. Tests 859 -> 865.
- **README proof table + honest limits** (writing gate,
  run #82): a "Check it in a minute" table now sits above
  the quickstart, each claim paired with the command or
  file that checks it, followed by what the repo cannot
  do yet (no PyPI package, models not bundled, English
  turn cues, YOLO/Piper licence obligations). The whole
  README passes the not-just-x slop check in code mode
  with 0 findings, down from 12. No code changed.
- **Workload-validated probe credit**
  (`soft_probe_workload=False`, example 81): a half-open
  probe that exercised nothing proves nothing -- circuit
  breakers need a request-volume floor before a success
  rate means anything. Any solid probe turn used to halve
  the flap score, even a 0.1 s "ok", laundering a proved
  offence. With the dial on, credit = min(1, probe-turn
  duration / `reanchor_max_duration_s`) of the halving;
  below quarter workload no credit and the speaker stays
  on probe for a workload-bearing turn; full workload is
  the old halving exactly. Partial credit cuts the
  cause-tagged ordinary component only -- the probe
  component needs a full receipt. Entries report
  `bank_probe_workload` / `bank_probe_credit`. It prices
  the probe halving and raises without
  `soft_probe_credit`.
  Tests 852 -> 859.
- **Unique-credit / shared-pool ledger** (inside
  `sense_credit=True`, example 80): Shapley credit split the
  score fairly but hid how much any one sense uniquely proves
  -- two strong senses each took ~half the credit while the
  score would barely move if either vanished. Leave-one-out
  attribution alone errs the other way, zeroing redundant-but-
  real senses (LOCO/Hi-Fi separates unique from redundant/
  synergistic for exactly this reason; PID likewise). Each
  claim now also carries `unique_credit` (leave-one-sense-out:
  V(full) - V(full without it)), `unique_credit_total`, and
  `shared_pool` = score - sum(unique), the redundant overlap
  no single sense owns (always >= 0 under noisy-OR; a lone
  sense's pool is 0), with `shared_pool_share` and
  `shared_pool_dominant` when a multi-sense score is mostly
  pool -- robustness if the senses are independent, echo if
  they are not; the ledger names the split, routing decides.
  Exported as `unique_sense_credit`; score and routing
  unchanged, default off is the plain score exactly. Wired
  through `fuse()` and `senses_fuse`.
  Tests 844 -> 852.
- **Cause-tagged flap components**
  (`soft_flap_cause_tagged=False`, example 79): one flap
  score decaying at one rate forgot a verified offence
  as fast as diarization noise. Scoped failure
  attribution says penalty must follow the cause: a
  probe re-open is proof the slot flipped under a
  half-open probe, an ordinary flip may be label noise.
  With the dial on the score splits by charging cause --
  ordinary component half-life return-window/2,
  probe-reopen component half-life window, twice as
  slow; the sum stays capped at 0.25 with components
  scaled proportionally so the cause mix survives, a
  re-open fills the remainder to the cap into the probe
  component, and probe-success halving cuts the ordinary
  component first (earned recovery forgives noise before
  proof). Composes with keep-priced dwell and
  two-half-life decay. It prices the flap penalty and
  raises if set without `soft_flap_penalty` above 0.
  Default off is the old score exactly; wired through
  `next_context` and `senses_context_carry`.
  Tests 839 -> 844.
- **Shapley sense credit** (`sense_credit=False`, example 78):
  a corroboration score never said which sense made the claim,
  so a sense riding along at near-zero marginal contribution
  looked like corroboration while the claim was silently
  unimodal. Following SHAPE (Shapley modality contribution +
  cooperation C = V(AB)-V(A)-V(B)), each claim now carries,
  opt-in, exact Shapley values over its modality coalitions
  under the noisy-OR value function: credits sum to the
  uncapped score (conservation), equal senses get equal credit,
  a dummy sense gets zero, `riding_along_senses` names present
  senses under 5% of the credit, and pairwise cooperation
  prices redundancy (always <= 0 under noisy-OR -- synergy is
  never invented). Credit for present senses pairs with
  per-claim vacuity for absent ones: one conservation ledger
  per claim. Score and routing unchanged; default off is the
  plain score exactly. Wired through `fuse()` (also exported
  as `shapley_sense_credit`) and `senses_fuse`.
  Tests 831 -> 839.
- **Two-half-life decay** (`soft_flap_two_half_life=False`,
  example 77): the flap score decayed at half-life
  return-window/2 whether the slot seeded clean returns or
  nobody spoke -- idle time forgave as fast as observed
  stability. BGP damping uses different half-lives for
  reachable vs unreachable routes, and reputation decay
  exists to force continuous good behaviour. With the dial
  on, the quarter-window after each soft restore that
  actually seeds a return decays at the usual half-life
  (window/2), idle stretches at half-life window, twice as
  slow; overlapping active stretches merge, never
  double-count, and a keep-priced dwell still holds full
  price first. Bounded, never a permanent floor. It prices
  the flap penalty and raises if set without
  `soft_flap_penalty` above 0. Default off decays uniformly
  exactly; wired through `next_context` and
  `senses_context_carry`. Tests 826 -> 831.
- **Per-claim vacuity attribution** (`per_claim_vacuity=False`,
  example 76): session-global ignorance priced every claim
  alike, but modality importance is claim-dependent -- a missing
  speech sense cannot contradict text-on-object, which never
  needed ears, while seen-and-heard is exactly the claim ears
  would have checked. Following the MCCF vacuity vector
  (uncertainty localised to the absent stream), each claim's
  ignorance is now, opt-in, the missing share among only the
  senses that could support or contradict its kind; the claim
  carries its vacuity vector, relevant/missing senses, its own
  score cap, and `cap_lift_sense` -- the one sense whose return
  lifts the cap most, so routing asks for that sense instead of
  a generic re-check. An irrelevant absent sense caps nothing,
  a relevant one can cap harder than the session share, and an
  unknown claim kind treats every expected sense as relevant
  (never a free pass). Raises without `expected_modalities`;
  default off is session-global ignorance exactly. Wired
  through `fuse()` and `senses_fuse`. Tests 817 -> 826.
- **Keep-priced-for** (`soft_flap_keep_priced=False`,
  example 75): flap-penalty decay started the instant a
  penalty charged, so half the price was gone after one
  half-life whether or not stability was ever proved --
  a brief quiet spell laundered churn. Prometheus
  `keep_firing_for` and the BGP hold-down timer hold the
  price for a dwell first. With the dial on, a charged
  score stays at full price for a quarter of the return
  window before the half-life clock starts; after the
  dwell decay proceeds exactly as before, never a
  permanent floor, and the 0.25 ceiling still caps the
  score. The probe re-open charge dwells too; the
  probe-success halving does not restart a dwell, earned
  recovery is not a new offence. It prices the flap
  penalty and raises if set without `soft_flap_penalty`
  above 0. Default off decays from the charge moment
  exactly; wired through `next_context` and
  `senses_context_carry`. Tests 812 -> 817.
- **Missing-sense ignorance mass** (`expected_modalities`,
  example 74): renormalising surviving fusion weights when an
  expected sense is absent sharpens the posterior precisely
  because contradicting evidence was removed, with no signal of
  what was not seen. Dempster-Shafer keeps ignorance as explicit
  mass on the universal hypothesis instead of redistributing it.
  Declare expected senses with weights (dict, or list for equal
  shares) on `fuse()` / `senses_fuse`: an absent sense's share
  becomes `ignorance_mass`, every corroboration score is capped
  at 1 - ignorance (uncapped score kept on the claim), routing
  sees the capped score, and `missing_senses` names what did not
  run. A sense below `min_confidence` counts as missing -- no
  usable evidence. Invalid declarations raise instead of being
  silently ignored. Nothing declared caps nothing, exactly as
  before. Tests 804 -> 812.
- **Two-flap arming** (`soft_flap_two_arming=False`,
  example 73): flap-penalty margin charged every soft-slot
  flip, so one legitimate change priced the slot like
  repeated churn. RFC 7196 raised the BGP suppress
  threshold because legacy damping punished legitimate
  change, and Prometheus alerts sit pending until the
  condition holds -- one breach is a blip, not a verdict.
  With the dial on the first flip in a round is free and
  only arms a pending mark; the penalty charges on the
  second flip inside the same return window, so a lone
  flip followed by quiet never prices the slot while
  repeated churn does. The pending mark clears when
  another speaker banks, when the window lapses (that
  flip becomes the new free first flip), on solid/poison,
  and when it charges. Combined with one-cut, the charged
  round caps further stacking; without it, every second
  flip charges. The probe re-open still sets the cap. It
  prices the flap penalty and raises if set without
  `soft_flap_penalty` above 0. Default off charges every
  flip exactly; wired through `next_context` and
  `senses_context_carry`. Tests 796 -> 804.
- **Debian package mirror** (`deb_facts` /
  `strip_deb_metadata`, example 72, tools
  `senses_deb_facts` / `senses_strip_deb`, CLI `deb`): a
  .deb is three nested witnesses -- the ar archive stamps
  every member with build moment and builder uid/gid, the
  control tar names Maintainer/Original-Maintainer/
  Uploaders in plain text (custom X-* fields ride along)
  and its maintainer scripts bake in /home/<name>/ paths,
  emails and curl/wget fetches, and the data tar repeats
  owner names per installed file beside setuid bits,
  device nodes, home-pointing symlinks and a changelog.gz
  signed with author name/email/date; debsigs members
  name the signer. All censused presence-only, never
  echoed. The original combination is the three-inventory
  divergence census: control's md5sums, the conffiles
  list and the data tar's actual files are three claims
  about one payload -- a file missing from md5sums, an
  md5sums entry with no file, a conffile that does not
  exist, or a checksum mismatch means the package was
  edited after building (or built by hand), each ranked
  as its own leak. Sensitive payload names (.env, id_rsa,
  *.pem, credentials) rank highest: a .deb installs them
  system-wide. zstd members are named not-censused
  (stdlib has no zstd), never silently passed. The strip
  rebuilds the ar with zeroed stamps, placeholdered
  control identity, same-length blanked script strings,
  zeroed data-tar owners/mtimes and blanked changelog
  author emails -- then recomputes md5sums for touched
  files so the three inventories agree again instead of
  diverging; payload contents (changelog excepted)
  SHA-256 proven identical. Signed packages, zstd and
  unknown non-underscore members refused; sensitive
  payload, setuid bits and script fetches kept as named
  warnings. Tests 790 -> 796, tools 45 -> 47.
  Version 0.10.0 -> 0.11.0.
- **Single-clock waiver budget**
  (`soft_single_clock_waiver=False`, example 71): ticket
  decay priced the same elapsed second twice -- while a
  challenger waited, the tenure extra faded with incumbent
  age and the ticket strength decayed, so combined relief
  exceeded what either clock alone grants (correlated
  evidence counted twice, the flaw Dempster-Shafer
  discounting exists to stop). With the budget on, total
  relief from the extra at issue is capped at the larger
  single-clock relief: promotion bar = plain +
  min(tenure_extra_now, tenure_extra_at_issue*(1-strength)).
  A prompt second turn still waives nearly all (ticket
  clock); a late one gets only the fade it waited for
  (tenure clock). It prices the decaying ticket and raises
  if set without `soft_ticket_decay`. Default off is ticket
  decay exactly; wired through `next_context` and
  `senses_context_carry`. Tests 783 -> 790.
- **Packaging honesty** (maintenance 2026-12-29): CI already
  proved Python 3.13 while the pyproject classifiers stopped
  at 3.12, so the future PyPI page would undersell a covered
  version; added the 3.13 classifier. Added the `py.typed`
  marker (declared as package data, `Typing :: Typed`
  classifier) so typed consumers honour the inline
  annotations. Two guard tests pin CI matrix == classifiers
  and the shipped marker. Tests 781 -> 783.
- **One-cut-per-round flap** (`soft_flap_one_cut=False`,
  example 70): flap-penalty margin charged every soft-slot
  flip, so a burst of soft turns in one breath stacked the
  score toward the cap as if the slot had churned across
  separate returns. TCP/Netflix congestion control cuts at
  most once per round trip, and RFC 2439 stops a suppressed
  route accumulating penalty so continued flapping cannot
  extend suppression. With the dial on the penalty is
  charged at most once per speaker-return round -- a round
  ends when another speaker banks or the return window
  lapses since the charge, and the next flip after that
  charges again, so churn across separate returns still
  compounds. An uncharged flip refreshes neither score nor
  decay timestamp; the probe re-open still sets the cap.
  It prices the flap penalty and raises if set without
  `soft_flap_penalty` above 0. Default off stacks exactly
  as before; wired through `next_context` and
  `senses_context_carry`. Tests 774 -> 781.
- **Ticket decay** (`soft_ticket_decay=False`,
  example 69): challenger probation's ticket was binary
  -- a second soft turn clearing the plain bar promoted
  however late it came. A doorkeeper that never clears
  admits everything, and forgetting-factor estimators
  weight old evidence by 0.5**(age/half-life), so the
  waiver strength now decays with half-life
  `soft_tenure_hangover_s/2` from the earning turn and
  the promotion bar is plain + tenure_extra*(1-strength):
  a prompt second turn waives nearly all the extra, a
  late one waives little and must win almost outright.
  The ticket timestamp never refreshes. It prices the
  ticket and raises if set without
  `soft_challenger_probation`. Default off is probation
  exactly; wired through `next_context` and
  `senses_context_carry`. Tests 767 -> 774.
- **Half-open probe credit** (`soft_probe_credit=False`,
  example 68): reuse split demoted a churned slot's
  restore, but recovery was still just decay. A circuit
  breaker admits a bounded probe after cooldown and lets
  the outcome decide, so with the dial on a demoted
  restore starts a probe (`bank_probe_started`): a solid
  turn earns recovery -- flap score halved (decayed to
  that moment) and kept, gradual rather than amnesty --
  while a soft turn flipping the slot again re-opens the
  breaker: score back to the 0.25 cap and the next
  restore demotes regardless of aged ratio. One probe
  per speaker; poison clears probe and re-open alike.
  It prices the reuse demotion and raises if set without
  `soft_reuse_split`. Default off is reuse split exactly;
  wired through `next_context` and `senses_context_carry`.
  Tests 760 -> 767.
- **Challenger probation** (`soft_challenger_probation=False`,
  example 67): tenure hangover held a newborn incumbent
  against every challenger short of a clear win, even when
  the same speaker kept talking soft. Cache-on-second-hit
  (doorkeeper / SLRU probation) mapped to the tenure bar:
  a challenger turned away ONLY by the tenure extra earns
  a ticket, and the same speaker's next soft turn clearing
  the plain margin/flap bar promotes past the hangover --
  two consecutive soft turns are evidence, one is noise.
  A turn failing the plain bar, a solid turn, or poison
  clears the ticket. It prices the tenure extra and raises
  if set without `soft_tenure_hangover_s`. Default off is
  reuse split exactly; wired through `next_context` and
  `senses_context_carry`. Tests 753 -> 760.
- **Reuse-threshold split** (`soft_reuse_split=False`,
  example 66): flap damping raised the admission bar, but
  a slot that already churned could still seed a return at
  its aged ratio. BGP suppress/reuse are different
  thresholds, so with the split on a soft restore must
  also clear aged ratio >= floor + flap_score/2 (score
  decayed to the return), else it restores priming at the
  floor cap only (`bank_reuse_demoted`). Admission stops
  new churn; the reuse split stops old churn seeding. It
  prices the flap score and raises if set without
  `soft_flap_penalty` instead of silently doing nothing.
  Default off is tenure hangover exactly; wired through
  `next_context` and `senses_context_carry`.
  Tests 746 -> 753.
- **Tenure hangover** (`soft_tenure_hangover_s=0.0`,
  example 65): flap damping prices a churning slot, but a
  tail banked a fraction of a second ago could still be
  evicted by the very next soft turn on noise. VAD
  min-speech-duration mapped to the slot: while the
  incumbent is younger than the hangover, a challenger
  must clear the margin bar by an extra
  `margin_eff * (1 - age/hangover)` -- aged + 2*margin_eff
  at age 0, fading to the plain margin bar as tenure is
  served, so it can never lock the slot. It prices the
  margin/flap bar and raises if set alone instead of
  silently doing nothing. Default 0 is flap-penalty
  exactly; wired through `next_context` and
  `senses_context_carry`. Tests 739 -> 746.
- **CLI event-file errors** (maintenance): `fuse` and
  `journal record` dumped a raw traceback on a missing file,
  invalid JSON, a non-list document, or a malformed event,
  while every other command returns a JSON error + hint.
  Both now share one loader and return
  `{"error": "bad_events", "hint": ...}` with exit 1.
  Tests 733 -> 739.
- **Flap-penalty margin** (`soft_flap_penalty=0.0`,
  example 64): a fixed hysteresis margin cannot tell a quiet
  soft slot from a churning one. BGP route-flap damping
  (RFC 2439) can: each displacement of a soft incumbent adds
  the penalty to that speaker's flap score, the score decays
  with a half-life of half the return window and is added to
  the admission margin, capped at 0.25 so suppression can
  never be permanent and a clear win always admits. A solid
  turn or poison clears the score with the slot. Default 0
  is fading Schmitt admission exactly; wired through
  `next_context` and `senses_context_carry`.
  Tests 726 -> 733.
- **Fading Schmitt admission** (`soft_admission_margin=0.0`,
  example 63): aged admission could thrash the soft slot
  near the crossover, alternating soft turns churning the
  seed text on noise -- the chatter a Schmitt trigger's two
  thresholds exist to stop (Silero VAD: onset 0.5, offset
  0.35). With a margin in (0, 0.5], a newcomer must beat
  the incumbent's aged ratio by `margin * (1 - age/window)`:
  full hysteresis for a fresh incumbent, fading to zero at
  the return-window edge so a stale tail never blocks
  freshness forever. Default 0 is aged admission exactly;
  wired through `next_context` and `senses_context_carry`.
  Tests 719 -> 726.
- **Aged soft-slot admission** (example 62): slot admission
  compared stored ratios, so an old strong soft tail blocked
  every fresher softer one forever -- the cache pathology
  TinyLFU admission plus aging exists to fix. A newcomer now
  must beat the incumbent's AGED effective ratio at its own
  start: fresh, the stronger tail holds; past the crossover
  the fresher softer tail takes the slot and restores at its
  own ratio, never laundered. Ties admit the fresher tail;
  `soft_bank_decay=False` restores stored comparison exactly.
  Tests 712 -> 719.
- **Soft-bank ageing** (`soft_bank_decay=True`, example 61):
  proof and freshness are different doubts, so both are
  priced. A banked soft tail's stored ratio now decays
  linearly toward the re-anchor floor as its age approaches
  the speaker-return window -- fresh restore near the stored
  ratio, window-edge restore at the floor cap, never below
  it and never a cliff to a total reset inside the window.
  A solid bank does not decay (its label was proof; the
  window already bounds freshness). Entries report effective
  `bank_ratio` plus `bank_stored_ratio`/`bank_age_s`;
  `next_context` and `senses_context_carry` gain the dial.
  Tests 705 -> 712.
- **Roadmap honesty guard** (maintenance 2026-12-29): ROADMAP
  still listed the PE mirror as the next container after
  examples 51 (PE) and 52 (Mach-O) had shipped; marked both
  done and added a docs-consistency test so an unchecked
  roadmap entry naming a shipped `*_mirror` example fails CI
  instead of waiting for a human audit. Tests 704 -> 705.
- **Soft-bank ratio memory** (example 60): a soft turn now
  banks in a separate soft slot WITH its fragility ratio
  instead of not banking at all, so a speaker whose only
  tail was soft restores it on return at a cap scaled by
  the stored ratio -- uncertainty survives the bank, never
  laundered to full, never a total reset. A fresh solid
  bank outranks the soft slot; the slot is proof-monotone
  (a softer turn never downgrades a better-proved tail);
  a solid turn clears it and poison evicts both slots.
  Incoming-soft + soft-bank cap is the weaker ratio
  (weakest link, not a product). Entries report
  `bank_soft_restore`/`bank_ratio`. Tests 697 -> 704.
- **Fragility-weighted cap**
  (`context_carry_plan(boundary_solid_s=0.5)`, example 59):
  flip distance is a distance, not a switch, so between the
  fragile edge (0.1 s) and the solid edge (0.5 s; solid
  words measured 0.59 s+) a labelled turn is soft --
  probably the named speaker, not proof. A soft turn may be
  primed and may seed the next decode, but the prompt cap
  scales linearly with flip distance from
  `reanchor_prompt_ratio` to full, priming in proportion to
  label evidence. A soft turn never banks and does not
  evict, so a maybe-other-speaker tail cannot be restored
  later at full cap. Entries report `boundary_soft`/
  `soft_previous`/`fragility_ratio`; `next_context` and
  `senses_context_carry` gain the dial; setting
  `boundary_solid_s=boundary_fragility_s` disables the band.
  Tests 690 -> 697.
- **Boundary-fragility guard**
  (`context_carry_plan(boundary_fragility_s=0.1)`,
  `next_context(next_boundary_flip_s=)`, example 58):
  word-to-speaker assignment flips when the diarization
  boundary crosses the word's midpoint, so the caller-measured
  flip distance `|boundary - midpoint|` says how fragile a
  label is -- a short "no" can flip on 0.03 s while solid
  words sit 0.6 s+ away. A labelled turn at or below the
  threshold gets no speaker-specific seed (neither bank
  restore nor previous tail, `boundary_fragile`), never banks
  and does not evict, and seeds the next decode at the
  re-anchor-scaled cap. No preceding overlap or short
  duration required; unlabelled carry and items without
  `boundary_flip_s` are unaffected. Blind spot stated: a turn
  the diarizer missed entirely has no nearby boundary and
  looks solid. Entries report `boundary_fragile`/
  `fragile_previous`; `senses_context_carry` gains the dial.
  Tests 683 -> 690.
- **Post-overlap re-anchor guard**
  (`context_carry_plan(reanchor_window_s=0.8,
  reanchor_max_duration_s=1.0, reanchor_prompt_ratio=0.5)`,
  example 57): diarization error stays elevated just after
  overlap ends and a short reply beside a boundary ("no")
  is handed to the wrong speaker by a tiny boundary shift,
  so a short clean turn starting within the window of an
  overlapped turn is re-anchoring -- its label is not yet
  proof of identity. It gets no speaker-return restore
  (`post_overlap_reanchor`), never enters the carry bank
  (and does not evict), and seeds the next decode at a
  prompt cap scaled by the ratio. A long clean turn
  re-anchors itself acoustically, so the overlap guard's
  restore path stays intact. Entries report
  `post_overlap_reanchor`/`reanchor_previous`/
  `prompt_cap_chars`; `senses_context_carry` gains the
  three dials. Tests 676 -> 683.
- **Overlap guard** (`context_carry_plan(overlap_tolerance=0.1)`,
  `next_context(next_overlap=)`, example 56): overlapped speech
  is where ASR blends two voices into one plausible wrong
  sentence, so an overlapped turn (explicit `overlap`, 2+ named
  `speakers`, or `overlap_ratio` above tolerance -- a small
  ratio is backchannel, not blend) never seeds the next decode
  (`overlap_previous`), is never primed itself, not even by a
  continued sentence or its own banked tail
  (`overlap_incoming`), and never enters the speaker carry
  bank. Unlike a loop it does not evict the bank: the speaker's
  earlier clean tail is still theirs. A speaker-return restore
  is not blocked by the other speaker's overlap, since its
  seed is the clean bank. Plan entries report
  `overlap_previous`/`overlap_incoming`; `senses_context_carry`
  gains `overlap_tolerance`. Tests 669 -> 676.
- **Prompt digit-masking** (`prompt_digit_census`,
  `context_carry_plan(mask_prompt_digits=True)`, example 55):
  a carried prompt is transcript-shaped conditioning -- the
  decoder writes the spelling it was given even when the
  speaker said something else, so a wrong digit in the prompt
  primes the same wrong digit in the next window. Carried
  prompts now keep names/style but not values: standalone
  numbers, amounts (grouping/decimal/currency), identifier-
  length grouped digits and spelled digit-word runs of 3+
  (a readback) are censused by class/digit-count (values
  never echoed) and removed; digits glued to letters (Q3,
  v2) and single digit words stay as vocabulary/language.
  Continued utterances are exempt (same sentence cut
  mid-speech; a loop there already resets), speaker-return
  restores are masked too, opt-out per call. Plan entries
  report `prompt_digits_masked`/`prompt_digit_classes`;
  `senses_context_carry` gains `mask_prompt_digits` and now
  also honours `speaker_return_max_gap_s` in dispatch.
  Tests 662 -> 669.
- **Headline-count guards** (maintenance): README's
  "662 tests, 45 MCP tools, 54 examples" line is now verified
  against the repo in CI (AST test-method count, live tool
  schemas, example files), and duplicate MCP tool names fail
  the suite instead of silently shadowing a schema.
  Tests 660 -> 662.
- **Speaker-scoped carry bank** (`context_carry_plan` speaker
  labels, `next_context(next_speaker=)`, example 54): with
  diarization labels, another person's words never prime this
  speaker -- a known speaker change resets hard. Instead of
  losing context at every turn change, each speaker's last
  trusted turn is banked: A-B-A restores A's own tail when A
  returns within `speaker_return_max_gap_s` (30 s default,
  `speaker_return_restore`, `source_index` names the banked
  turn), a stale return resets (`speaker_return_stale`), one
  side unlabelled resets (`speaker_unknown`, sameness
  unprovable), and a looped/untrusted/empty turn evicts that
  speaker's bank entry so poison can never be restored. The
  other speaker's loop does not block a restore (the seed is
  the returner's own words); a continued segment outranks a
  label change (same utterance, diarization noise).
  Unlabelled histories unchanged. Tests 654 -> 660.
- **Context-reset guard** (`context_carry_plan`/`next_context`,
  `senses_context_carry` tool, example 53): trust-gated ASR
  context carry. Whisper-style conditioning on previous text
  keeps split sentences consistent and lets one looped window
  poison every later one; the known guardrail is time alone
  (>1.5 s gap = hard boundary). This plan gates on trust too,
  in precedence order: empty previous breaks the chain, looped
  previous never seeds (not even a continued piece), continued
  max-length-cut utterance always carries, long pause resets,
  untrusted (non-accept guard) previous resets, otherwise a
  tail-capped prompt carries. `listen_stream` honours it live:
  transcribers accepting `initial_prompt=` receive the carried
  prompt or None on reset (Whisper adapter passes it through);
  plain `transcriber(segment)` unchanged. Tests 647 -> 654,
  tools 44 -> 45.
- **Mach-O container mirror** (`macho`, `senses_macho_facts` +
  `senses_strip_macho` tools, CLI `macho`): the third
  executable sibling -- no build timestamp, but the load
  commands are a witness list. LC_UUID joins this build to
  any .dSYM that surfaces; LC_RPATH and dylib install names
  spelled as the build machine spelled them (routinely
  /Users/<name>/..., classified home-user/CI/absolute/
  loader-relative/system, never echoed); LC_SYMTAB local +
  stab debug symbols, __DWARF segment, LC_BUILD_VERSION
  toolchain + LC_SOURCE_VERSION revision. Code-signature
  SuperBlob census: signing identity, team ID, entitlements
  (key occurrences counted, never echoed), CMS envelope,
  hardened runtime -- with signature-story divergence
  (ad-hoc beside a team ID, entitlements without CMS) and
  fat-slice divergence (one slice signed/UUID'd, one not)
  as the invented combination. MH_CORE memory dumps and
  MH_DSYM debug companions named; home-path strings,
  overlay bytes. Presence-only. Strip blanks UUID/rpaths/
  symbol+string tables/note/ident/linker-option/dyld-env/
  home strings in place (size-preserving), masked SHA-256
  proving only blanked ranges changed; code-signed (ad-hoc
  included) and core dumps refused, install names/build+
  source versions/overlay kept as warnings. Example 52.
  Tests 641 -> 647, tools 42 -> 44.
- **PE container mirror** (`pe`, `senses_pe_facts` +
  `senses_strip_pe` tools, CLI `pe`): the release build names
  its builder -- the debug directory's CodeView record holds
  the absolute PDB path exactly as the build machine spelled
  it (routinely C:\\Users\\<name>\\..., classified
  home-user/CI/absolute/relative/filename, never echoed)
  plus the GUID+age that correlate this binary with any PDB
  that surfaces; modern SDKs add a PDB-checksum entry, an
  embedded Portable PDB inside the binary, or a reproducible
  marker. Witness-divergence census: COFF vs per-entry debug
  timestamps disagreeing, a reproducible marker beside a
  wall-clock timestamp, Rich toolchain header (DanS..Rich
  XOR entries), version-resource identity keys
  (CompanyName/OriginalFilename/Comments, presence only),
  Authenticode certificate, legacy COFF symbol table,
  home-path assert/__FILE__ strings, overlay bytes.
  Presence-only, values never echoed. Strip blanks
  timestamps/linker/checksum/CodeView GUID-age-path/
  PDB-checksum/embedded-PDB/Rich/symbol-table/home strings
  in place (size-preserving), masked SHA-256 proving only
  blanked ranges changed; signed binaries refused (blanking
  invalidates Authenticode), version values/import-export
  names/overlay kept as warnings. Example 51. Tests
  635 -> 641, tools 40 -> 42.
- **ELF container mirror** (`elf`, `senses_elf_facts` +
  `senses_strip_elf` tools, CLI `elf`, 2026-12-28): the binary
  names its builder -- DWARF debug sections embed
  /home/<username>/ source paths (home-path hits counted,
  username never echoed, rank 4), .comment stamps the exact
  compiler, .GCC.command.line can carry the full recorded
  build command, .symtab keeps local names, .gnu_debuglink/
  debugaltlink name the separate debug file and with the GNU
  build-id form a join key to the unstripped twin,
  DT_RPATH/DT_RUNPATH name builder library directories, Go
  buildinfo carries module versions + VCS revision in
  allocated data, executable stack / W+X segment / setuid bit
  censused, ET_CORE named a memory dump (rank 4), overlay
  bytes past the declared ELF named. Presence-only, nothing
  executed. Strip blanks comment/command-line/debug/symtab/
  build-id/debuglink in place (size-preserving), allocated
  executable sections SHA-256 proven identical; RPATH,
  interpreter, dynamic symbols, Go buildinfo and overlay kept
  as warnings; ET_CORE refused. Verified on real /bin/true
  and the Python binary. Example 50. Tests 630 -> 635,
  tools 38 -> 40. Version 0.9.0 -> 0.10.0.
- **ISO 9660 container mirror** (`iso`, `senses_iso_facts` +
  `senses_strip_iso` tools, CLI `iso`): one disc, three
  inventories -- the plain tree mangles names to 8.3, a Joliet
  supplementary descriptor carries a second tree with real
  UCS-2 names, and Rock Ridge system-use entries carry a third
  (NM real names, PX uid/gid, SL symlink targets, TF
  creation/access/attribute/backup timestamps); sensitive
  names visible only in the Joliet/Rock Ridge tree rank above
  plain-tree ones, because the sharer checked the wrong
  inventory. Volume descriptors name the publisher and data
  preparer (or a "_" extended-information file), the authoring
  application, volume dates with GMT offsets and a 512-byte
  application-used area; El Torito adds a boot catalog with a
  manufacturer ID string, sectors 0-15 can hide an isohybrid
  MBR/GPT, a UDF bridge is named not-censused, and bytes past
  the declared volume ride along. Presence-only, values never
  echoed. Strip blanks identifiers/dates/owner ids in place
  (size-preserving, extents stay valid), file-data extents
  SHA-256 proven identical; names in all three trees, symlink
  targets, boot image, volume label and system area kept as
  warnings. Example 49. Tests 624 -> 630, tools 36 -> 38.
- **RAR container mirror** (`rar`, `senses_rar_facts` +
  `senses_strip_rar` tools, CLI `rar`): -p hides contents, not
  inventory -- the RAR5/RAR4 header chain lists without the
  password, carrying the archive's original name + creation
  time, the comment, Unix owner NAMES/ids, creation/access/
  nanosecond times, a BLAKE2sp hash of the unpacked data
  (untweaked under encryption it fingerprints the plaintext),
  old-version markers (superseded copies kept), redirection
  targets, NTFS ACL SIDs and alternate data streams
  (Zone.Identifier), quick-open cached headers, recovery
  record, SFX prefix and appended bytes; only header
  encryption (-hp) hides names, named not-censused instead of
  clean. Presence-only, values never echoed. Strip rebuilds
  the header chain dropping those records/service headers,
  mtimes, prefix and appended bytes, header CRCs recomputed,
  file data areas SHA-256 proven identical; header-encrypted
  archives and unknown records refused, names/redirections/
  old-version entries/encryption records kept as warnings.
  Example 48. Tests 618 -> 624, tools 34 -> 36.
- **7z container mirror** (`sevenzip`, `senses_sevenzip_facts` +
  `senses_strip_sevenzip` tools, CLI `sevenzip`): the password
  hides contents, not inventory -- the end header (names, sizes,
  CRCs, creation/access/modification FILETIMEs at 100ns ticks,
  Windows attributes with Unix mode in the high bits, anti-item
  deletion markers that still name deleted files, kDummy padding)
  is usually LZMA-compressed but not encrypted, so it lists
  without the password; only header encryption (AES-256 coder in
  the encoded header) hides names, and that state is named
  not-censused instead of clean. Encoded headers decoded with
  stdlib Copy/LZMA1/LZMA2 under a cap, coder chain censused
  (AES/BCJ/solid), appended bytes and CRC mismatches named,
  presence-only. Strip rebuilds signature + packed streams +
  plain header dropping times/attributes/dummy padding (old
  encoded-header bytes not carried over), packed payload
  SHA-256 proven identical; encrypted/undecodable headers
  refused, names/anti-items kept as warnings. Example 47.
  Tests 612 -> 618, tools 32 -> 34.
- **Font container mirror** (`font`, `senses_font_facts` +
  `senses_strip_font` tools, CLI `font`): the name table names
  people -- designer/manufacturer/unique-ID (build serials,
  usernames)/URLs/description/sample-text kinds, email or local
  build path in any record, head build timestamps, OS/2 vendor
  code + embedding-restriction licence bits, DSIG signer,
  FontForge stamp, glyph names/subset glyph count, unknown
  tables, gap/trailing bytes; WOFF extended-metadata XML element
  kinds (licensee = the exact customer the font was sold to) +
  private data block; WOFF2 inner honestly not censused, TTC
  union census. Presence-only, values never echoed. Strip
  rebuilds sfnt/WOFF: DSIG/FFTM/meta dropped, names reduced to
  family/style/full/PostScript + copyright/licence (contact-
  bearing records dropped), timestamps zeroed, vendor code
  blanked, glyph names dropped, WOFF blocks dropped, checksums
  recomputed, untouched tables SHA-256 proven identical;
  WOFF2/TTC refused. Verified on real DejaVuSans. Example 46.
  Tests 608 -> 612, tools 30 -> 32.
- **SQLite container mirror** (`sqlite`, `senses_sqlite_facts` +
  `senses_strip_sqlite` tools, CLI `sqlite`): DELETE is not
  erasure -- deleted cells survive in freelist pages, freeblocks
  and the unallocated gap unless secure_delete was on (the file
  does not record it), so remnants are measured as nonzero bytes
  by a manual header + page walk, database never opened, cell
  content never echoed. application_id/user_version fingerprint,
  change-counter write history, WAL/journal sidecars (stale share
  or uncheckpointed rows), reserved bytes, appended bytes, one
  share_gate. Strip rebuilds live rows only with VACUUM INTO,
  zeroes the fingerprint, schema shape + per-table row counts
  proven identical; sidecar/reserved-byte databases refused.
  Example 45. Tests 604 -> 608, tools 28 -> 30.
- **Wrapper mirror** (extends TAR mirror): xz/bzip2-wrapped TARs
  censused under the same decompression cap -- xz integrity-check
  type named (none = no check), BCJ filter = executable-content
  hint, dictionary-size code, concatenated streams and wrapper
  trailing bytes named (xz stream padding honoured); zstd
  frame-walked without a decoder: skippable user-data frames
  (arbitrary bytes every decoder skips), dictionary ID, declared
  content size, concatenated frames, trailing bytes -- inner TAR
  honestly not censused, never claimed clean. Strip accepts
  xz/bzip2 (wrapper dropped, named), refuses zstd. Example 44.
  Tests 600 -> 604.
- **TAR container mirror** (`tar`, `senses_tar_facts` +
  `senses_strip_tar` tools, CLI `tar`): ZIP hides owners behind
  numeric extras, ustar writes uname/gname as plain text in every
  header plus uid/gid/mtime; pax headers add atime (last READ),
  ctime, comment, SCHILY.xattr/security keys, PaxHeaders.<pid>
  path; GNU longname/sparse/volume/dumpdir, symlink/hardlink/
  device nodes, setuid, appended bytes after end blocks, gzip
  original filename/mtime -- presence-only, names/values never
  echoed (pax keys only), one share_gate. Strip rebuilds plain
  ustar (owner blank, uid/gid/mtime zero, modes normalised,
  pax/GNU/junk dropped), payloads SHA-256 proven identical;
  link/device/sparse/duplicate/traversal refused. Example 43.
  Tests 595 -> 600, tools 26 -> 28.
- **README CLI surface completed** (maintenance): the CLI block was
  missing audio/video/archive/document/turn/readback/check-id/
  reconcile/fuse/tool/serve; all now listed and verified runnable,
  with docs-consistency guards (every CLI subcommand in README,
  every example in examples/README) so the front door cannot drift
  silently again. Tests 593 -> 595.
- **Archive container mirror** (`archive`, `senses_archive_facts`
  + `senses_strip_archive` tools, CLI `archive`): the ZIP shared
  after stripping re-leaks at archive level -- central directory
  never compressed/encrypted (inventory readable for password
  entries), uid/gid (0x7875) + NTFS/UT extra fields, DOS-local
  vs UT-UTC timezone inference, archive/entry comments,
  __MACOSX/._ AppleDouble + .DS_Store/Thumbs.db, symlink/setuid,
  sensitive/traversal/duplicate names, prepended SFX stub,
  appended bytes after EOCD -- presence-only, names/values never
  echoed, one share_gate. Strip rebuilds junk-free, comments/
  extras removed, times/permissions normalised, payloads
  SHA-256 proven decompressed-identical; encrypted/symlink/
  duplicate/bomb-shaped refused. Example 42. Tests 589 -> 593,
  tools 24 -> 26.
- **Timed telemetry track census** (`video`): run #38 extension.
  GoPro gpmd/GPMF, DJI djmd/dbgi and Google camm per-second GPS
  is a timed TRACK, not a tag -- tag clearing and box stripping
  leave it in mdat. video_facts now pairs hdlr+stsd per track
  (telemetry_gps_track rank 4, timed_metadata_track 3, timecode
  2; vendor handler names classified, never echoed), Matroska
  S_* / type-17 subtitle tracks named, and strip_video_metadata
  warns RETAINED with verdict inspect_output instead of clean.
  Example 40. Tests 584 -> 586.
- **Video container mirror** (`video`, `senses_video_facts` +
  `senses_strip_video` tools, CLI `video`): completes the
  container ladder across image/audio/document/video. MP4/MOV
  box walk (brands, faststart, duration, tracks/codecs/
  dimensions; GPS ©xyz/loci/Apple location key, content
  identifier, device make/model/software, encoder, unknown
  uuid, nonzero free/skip padding, subtitle track, structural
  creation times) and WebM/Matroska EBML walk (DocType, codecs,
  muxing/writing-app fingerprints, LOCATION tag, embedded-file
  attachments, hidden chapters, nonzero Void) — presence-only,
  values/names/titles never echoed, trailing bytes after the
  logical end ranked magic x size-share, one share_gate.
  strip_video_metadata drops udta/meta/uuid/free/skip (C2PA kept
  by default), zeroes mvhd/tkhd/mdhd times and rewrites
  stco/co64 chunk offsets for removed bytes; mdat verbatim,
  SHA-256 proven. Fragmented MP4 and EBML strip refused
  honestly. Example 39. Tests 578 -> 584, tools 22 -> 24.
- **FLAC/Ogg container mirror** (`audio`): run #36 extension.
  FLAC metadata-block walk (STREAMINFO rate/channels/duration,
  Vorbis-comment keys presence-only with sensitive
  LOCATION/CONTACT keys ranked up, picture/application/cuesheet/
  reserved blocks, nonzero PADDING named as a hiding place);
  Ogg page walk + packet assembly (codec named, chained links
  counted, sequence gaps and CRC mismatches named, trailing
  bytes after the last page ranked). strip_audio_metadata now
  covers both: FLAC keeps STREAMINFO/SEEKTABLE + frames
  verbatim; Ogg empties comment packets and re-pages (CRC
  recomputed, per-packet granules preserved, chain links kept
  with a warning, corrupt pages refused). Payload SHA-256
  proven, values/serials never echoed. Example 38.
  Tests 568 -> 578.
- **Audio container ladder + selective stripper** (`audio`,
  `senses_strip_audio` tool): ears mirror of the image ladder.
  Players decode fmt/data or MPEG frames and skip the rest, so
  WAV LIST INFO tags, bext originator/UMID, iXML production
  notes, _PMX XMP, embedded id3, unknown chunks, nonzero
  JUNK filler and bytes appended after the RIFF logical end
  travel invisibly; MP3 carries ID3v2 cover art/comments/
  lyrics/PRIV/GEOB embedded objects in front and ID3v1/APE
  tags behind. audio_facts censuses presence-only (values
  never echoed), ranks trailing bytes magic x size-share, one
  share_gate. strip_audio_metadata filters at container level
  (WAV fmt/fact/data verbatim, C2PA provenance kept by
  default; MP3 frames verbatim), proves payload SHA-256
  identical, re-runs audio_facts on output, refuses
  in-place/unknown/truncated with no output. Sample-hidden
  data (LSB stego, watermark) is not removed; receipt says
  so. Example 37. Tests 557 -> 568.
- **Selective lossless image stripper** (`imaging.strip_image_metadata`,
  `senses_strip_image` tool): detection without the fix is half a
  gate, but nuking all metadata flips portrait photos (orientation
  lives in EXIF), shifts wide-gamut colour (ICC) and silently ends
  the C2PA provenance chain. Container-level segment/chunk filter
  for JPEG/PNG/WebP/GIF removes EXIF/XMP/IPTC/comments/PNG text/
  trailing bytes, copies pixel payload verbatim and PROVES it
  (payload SHA-256 recomputed on input and output, image_facts
  re-run on output, receipt verdict). Orientation (minimal
  one-tag EXIF), ICC and C2PA kept by default; opt-outs named in
  warnings. Refuses in-place/unknown/truncated with no output.
  Pixel-hidden data (LSB stego, invisible watermark) is not
  removed and the receipt says so. Example 36. Tests 547 -> 557.
- **Image container ladder** (`imaging`): a picture is a
  container. Decoders stop at the logical end (JPEG EOI, PNG
  IEND, GIF trailer, declared BMP/WebP size) and ignore what
  follows, so appended archives/programs travel invisibly
  (EOF steganography/polyglot). image_facts now walks the
  structure to the logical end (never a naive byte search:
  EXIF thumbnails carry their own EOI, IDAT can spell IEND),
  ranks trailing bytes magic x size-share (program/script 5,
  archive polyglot 4, nested document/image or majority-of-file
  3, unknown/text 2), censuses metadata leaks presence-only
  (EXIF GPS 4, device serial 3, device/datetime/PNG text keys/
  XMP/C2PA/IPTC/comments 2; coordinates and values never
  echoed), names extension mismatches, and ends in one
  share_gate verdict. Example 35. Tests 538 -> 547.

## 0.9.0 — 2026-12-27
- **OOXML embedded-object ladder** (`docfacts`): the PDF
  embedded-file ladder's OOXML mirror. A macro-free DOCX can
  carry a second document -- `embeddings/oleObject*.bin` is an
  OLE Package (any file behind a sender-chosen icon), ActiveX
  parts are controls, and `w:altChunk` imports another part
  into the body on open, so a wrapper importing an RTF hands
  Word's RTF parser its OLE objects. document_facts now ranks
  embedded parts part x magic x import-trigger x size-share:
  packaged-program magic 5, OLE Package/ActiveX/altChunk-RTF 4,
  broken altChunk chain and dominant-payload wrappers 3,
  embedded chart workbook 2. Declared content-type lies
  (.xml mapped to application/rtf) are named; only 512-byte
  headers are sniffed, nothing extracted; parse_ready
  unchanged. Example 34. Tests 529 -> 538.
- **PDF embedded-file payload ladder** (`docfacts`): a PDF is a
  container and text extraction never reads its attachments, so
  document_facts now censuses /EmbeddedFiles//Filespec/
  /EmbeddedFile/FileAttachment markers and ranks each named
  attachment extension x disguise x opener. Presence alone is
  not suspicion (PDF/A-3 XML invoices rank 1, AFRelationship
  named); executable/script and settings/shortcut bypasses
  (.SettingContent-ms -- the type Acrobat does not block) rank
  5, macro documents 4, office/archive carriers 3, nested PDF
  and unknown types 2. Double-extension and bidi-control name
  disguises are named; a payload beside a /Launch or
  JavaScript opener is a self-contained dropper. Launch/
  SubmitForm /F targets are never mislabelled attachments;
  parse_ready unchanged (extraction ignores attachments).
  Example 33. Tests 521 -> 529.
- **PDF action ladder + hex-name deobfuscation** (`docfacts`): the
  OOXML fetch-on-open ladder's PDF mirror. Action type alone never
  decides -- /URI on a link is a hyperlink, under /OpenAction it is
  a no-click phish; /Launch runs a program, /SubmitForm posts the
  form, /GoToR opens a remote document, /GoTo//Named stay benign
  navigation. document_facts now censuses /S action types, crosses
  them with /OpenAction//AA triggers (co-occurrence basis named,
  wiring never fabricated), deobfuscates hex-escaped names
  (/J#61vaScript) that evade raw-name scans, and redacts URI
  targets to scheme+host+extension. Example 32. Tests 513 -> 521.
- **External relationships: fetch-on-open ladder** (`docfacts`):
  a macro-free OOXML file can still phone home -- Word fetches an
  attachedTemplate (macros inside) on open, an external image is a
  tracking pixel on render, an external workbook/OLE/DDE link pulls
  data, a UNC/SMB target can leak an NTLM hash, while a hyperlink
  only fires on click. document_facts now scans capped
  `_rels/*.rels` parts (DOCTYPE refused, never fetched) and ranks
  every TargetMode=External relationship by what happens without a
  click, with targets redacted to scheme+host+path-extension
  (userinfo/query/fragment named present, never echoed) plus an
  Excel externalLink DDE/OLE descriptor census. parse_ready stays
  honest: text extraction never fetches, opening in Office is the
  named danger. Example 31. Tests 505 -> 513.
- **Maintenance: example 02 degrades honestly** -- the read_document
  degradation mirror returns facts + `missing_senses` with no
  `markdown` key, but example 02 still indexed it unconditionally
  and crashed with a raw KeyError without the [documents] extra
  (CI missed it: the zero-dep job excluded 02). Example now prints
  container facts + the named install hint; new subprocess test
  accepts either honest outcome and never a traceback; CI zero-dep
  job now runs 02 too. Tests 504 -> 505.
- **Gate extensions: speak mirror + sayability, stream silence
  gate, scanned-PDF OCR route** (`pipeline.Senses.speak`,
  `voices.speech_text_facts`, `streaming._emit`,
  `docfacts` PDF census): speak() degrades like every other
  sense -- voice facts, license verdict and a sayability audit
  always, named pip hint when Piper is missing, never a
  fabricated WAV. Piper does no text normalization, so the audit
  names risky spans with offsets (abbreviation full stops that
  can end a sentence, currency/percent/slash-date/URL/markdown
  read symbol-by-symbol, all-caps acronyms, >40-word sentences)
  and never rewrites -- ambiguous facts are the caller's to
  decide; plain control text stays clean. Streaming ears get
  pre-ASR gate parity: digital-silence streams/segments are
  gated before the transcriber. PDFs get a two-signal scanned
  verdict (font census + image census: images with <2 fonts =
  scanned-likely, one font is a scanner stamp; images+fonts =
  mixed/searchable, text first; blank/vector is not a scan;
  object streams downgrade to possible, census basis named),
  and near-empty extraction (<25 non-space chars) on a scan
  names the OCR route instead of silent empty markdown.
  Example 30. Tests 489 -> 504.
- **Degradation mirrors + pre-ASR / pre-parse gates + crest-aware
  gain** (`pipeline.Senses.listen` / `read_document`,
  `audio.audio_facts` gain_suggestion): listen() and
  read_document() now degrade like look() -- stdlib facts always,
  each model sense runs when installed (Silero else energy VAD,
  Whisper, MarkItDown), a named pip hint per missing sense,
  senses_ran accounting, nothing fabricated. Digital silence is
  gated before Whisper (where it hallucinates); parse_ready=false
  (encrypted PDF, zip-bomb shape, encrypted entries, empty)
  refuses before MarkItDown inflates anything, facts + named
  issues returned, extra events still fused. Crest-aware gain:
  RMS-target gain capped by -1 dBFS peak headroom, wide crest
  names the loudness shortfall and points at compression/
  limiting instead of more gain; basis named rms_not_lufs (no
  K-weighting/gating claimed); silence/clipped get no gain
  number. Suggested, never applied. Example 29. Tests 480 -> 489.
- **Zero-model documents: container facts + parse-ready verdict**
  (`docfacts.document_facts`, `senses_document_facts` tool,
  `document` CLI): completes the eyes/ears/documents zero-model
  trio. Format from magic/container, never the extension -- a
  lying name is flagged (PDF as .docx, macro project under a
  macro-free .xlsx). PDF: version, revisions (incremental-update
  %%EOF count), encryption, page count with its basis (pages-tree
  /Count, visible page objects, or unknown under object streams),
  raw active-content names (/JavaScript, /OpenAction, /Launch...)
  with the scan basis named -- absence is not proof of safety.
  ZIP/OOXML/EPUB/ODF: central-directory claims only, nothing
  extracted -- entries, claimed uncompressed size, compression
  ratio with zip-bomb shape (>100:1 past 50 MiB), macro parts,
  traversal/duplicate/encrypted entries, nested archives, core
  properties read capped with DOCTYPE refused. OLE2/RTF named not
  inspected; text encoding/lines/longest line. Example 28.
  Tests 468 -> 480.
- **Zero-model ears: audio facts + ASR-readiness verdict**
  (`audio.audio_facts`, `senses_audio_facts` tool, `audio` CLI):
  pure-stdlib WAV container + sample facts (PCM 8/16/24/32 and
  float, extensible fmt) -- duration, peak/RMS dBFS (silence is
  None, never -inf), clipped fraction, DC offset, low-energy
  silence fraction + longest run over 20 ms windows, per-channel
  peak/RMS with dead/split-channel detection (stereo call, one
  speaker per channel). Readiness verdict names each fix:
  resample to 16 kHz, narrowband below 16 kHz (upsampling adds
  nothing), downmix-or-split, too quiet, clipped at capture
  (waveform destroyed, normalization cannot recover it), mostly
  low energy (VAD before ASR), truncated data chunk. Compressed
  formats sniffed and named, not decoded by guessing. Energy is
  not speech. Example 27. Tests 458 -> 468.
## 0.8.0 — 2026-12-27
- **Zero-model eyes: image facts + honest look() degradation**
  (`imaging.image_facts`, `senses_image_facts` tool, `look` CLI):
  pure-stdlib header facts for PNG (color type, bit depth,
  interlace, APNG frames), JPEG (progressive vs baseline,
  components, EXIF orientation with stored vs display dimensions
  -- phone photos are stored sideways and grounding against the
  wrong axes mirrors every box), GIF (real sub-block frame walk,
  not a 0x2C byte scan), BMP (top-down, bit depth) and WebP
  (VP8X/VP8L/VP8, alpha, animation). Unknown/truncated files say
  so instead of raising or inventing numbers. `Senses.look()` no
  longer fails all-or-nothing: facts always, YOLO/PaddleOCR each
  run when installed, a named pip hint per missing sense, never a
  fabricated detection. Committed PNG fixture
  (`tests/fixtures/photo.png`), example 26. Tests 447 -> 458.
- **Probe ramp + ack-window decay + censored bound**
  (`readback.learned_starting_budget` / `learned_ack_window`):
  voice recovery ramps -- each clean pair of learned-skip
  resolutions earns ONE voice try back (`probe_ramp_level`,
  capped at base), never 0 -> full base on two proofs. Ack
  windows are now the decay-weighted p90 (30-day half-life,
  explicit `now=` or latest matched outcome, undated weigh 1
  and are counted; unweighted p90 and Kish effective sample
  size reported beside it), and samples decayed below half
  the minimum fall back to the stakes default
  (`default_stale_samples`) -- last quarter's fast acks cannot
  shrink today's window. Censored bound: unacknowledged hops
  are right-censored (latency beyond the expired window);
  once censoring reaches the p90 tail (>=10%, >=2 censored,
  >=10 hops) the true p90 is unbounded there, the acked p90
  is a lower bound, `window_too_short` is named and the
  window never shrinks below the stakes default
  (`learned_p90_censored_floor`). Tool ack_window `now`/
  `half_life_days`, example 25. Tests 436 -> 447.
- **Docs consistency guards** (maintenance): README example list
  had drifted -- examples 21-24 shipped unlisted; now linked with
  one-line summaries (each verified runnable). New
  `tests/test_docs_consistency.py` fails CI if an example is not
  linked from the README, an internal markdown link breaks, or
  `__init__.__version__` and `pyproject.toml` disagree. Tests
  433 -> 436.
- **Debounce + receiver-targeted whisper + decaying clean
  counter-evidence** (`readback.repeat_ask_field_ranking`):
  fresh promotion now needs avoidable re-asks on >=2 distinct
  UTC days (`min_distinct_days`) -- two re-asks in one bad
  shift are one incident with correlated causes, not a layout
  verdict (`debounce_single_episode`); undated re-asks prove no
  span. A `receiver_specific` field promotes only into packets
  targeted at the culprit receiver (`target_receiver`,
  `promotion_scope=receiver_targeted`, packet derives the
  target from its recommended channel/human) instead of being
  suppressed everywhere. Clean counter-evidence decays at the
  60-day field half-life: a receiver vetoes only with >=2 raw
  AND >=1.0 effective clean handoffs
  (`clean_receiver_evidence`), so last quarter's clean record
  cannot block today's re-asks forever. Tool
  `target_receiver`, CLI `readback --target-receiver`,
  example 24. Tests 424 -> 433.
- **Promotion hysteresis + asymmetric decay + per-receiver
  slicing** (`readback.repeat_ask_field_ranking`): the
  check-first whisper stops flip-flopping and stops blaming
  layout for one screen. Field evidence now decays at a 60-day
  half-life while channel evidence stays at 30 -- channel
  quality drifts, a layout bug persists until fixed, so its
  evidence ages slower (`field_half_life_days` on the packet
  and tool routes). Per-receiver slicing: a field re-asked
  avoidably by one receiver while another took >=2
  acknowledged handoffs clean is `receiver_specific` -- that
  receiver's UI, not the packet -- and is not promoted;
  concentration without clean counter-evidence still promotes
  and is flagged (`by_receiver`, `clean_receivers`).
  Hysteresis: `currently_promoted` holds the whisper through
  the [0.5, 1.0) deadband below the promotion bar, a
  challenger displaces a live incumbent only by a full bar of
  margin, and below 0.5 (or receiver-specific) the incumbent
  is demoted; every outcome names its `promotion_basis`. Tool
  `currently_promoted`/`field_half_life_days`, CLI
  `readback --currently-promoted`, example 23. Tests 411 ->
  424.
- **Hop journal + total-wait cap + voice recovery probe**
  (`readback.learned_ack_window` / `escalation_wait_plan`):
  ack windows stop being defaults. Each escalation hop journals
  its measured `ack_latency_seconds` and hop number (journal
  migrates in place; old rows keep NULL latency, never invented),
  and the window becomes the p90 of measured latencies per
  channel (>=5 samples, clamped [15s, 2x stakes default]; mean
  hides the tail that stampedes). Unacknowledged hops are
  censored -- latency on an unacked packet raises, never averaged
  at the cutoff. Per-hop windows work backward from the caller's
  total patience (`escalation_wait_plan`, stakes caps, 15s floor,
  shrink to fit, cap below floor raises); `reescalation_check`
  shrinks later hops to the remaining total and ends in
  `terminal_total_wait_exceeded` when patience is spent, even
  with channels untried -- acknowledgement still beats the cap.
  Recovery is a circuit-breaker half-open probe: two consecutive
  clean `learned_skip_voice` resolutions earn exactly one voice
  try back (a learned skip must not be permanent); a failed
  probe breaks the streak and re-opens the skip. Tool
  outcomes+ack_window / packet+wait_plan routes, CLI
  `readback --ack-latency-seconds --hop --total-elapsed-seconds
  --wait-plan`, example 22. Tests 388 -> 411.
- **Repeat-ask field ranking + channel decay**
  (`readback.repeat_ask_field_ranking`): the packet layout now
  learns from its own failures. The field receivers re-ask
  avoidably most is promoted into the next packet's whisper as
  check-first -- at most ONE field, because operator attention
  is scarce and a panel of ten things makes the human slower;
  menu-risk contents (offered readings/attempts) never enter the
  whisper. Promotion needs >=2 avoidable re-asks with >=1.0
  decayed weight: one re-ask is an anecdote, two from last
  quarter are stale. Policy re-verification / corrected / late /
  hidden re-asks are excluded and counted, never designed away;
  unacknowledged packets cannot be re-asked from. Learned
  channel evidence decays with the same 30-day half-life as
  credibility (>=2 raw wins AND >=1.5 decayed wins to outrank
  the heuristic; raw counts kept honest beside effective ones),
  so a channel that worked last quarter stops rewiring today's
  routing and starting budget. Decay reference is explicit
  `now=` or the latest dated outcome -- reproducible, never a
  hidden wall-clock; undated outcomes weigh 1 and are counted;
  future timestamps raise (clock skew named). Journal preserves
  outcome `ts`. Tool outcomes+field_ranking route, CLI
  `readback --field-ranking --now`, example 21.
  Tests 370 -> 388.
- **Re-escalation + learned starting budget**
  (`readback.reescalation_check` / `learned_starting_budget`):
  delivery is not acknowledgement -- a packet nobody picked up
  has handed nothing off. `reescalation_check` waits a bounded
  stakes-scaled ack window (caller-waiting defaults, override
  per call), acknowledgement stops the chain even past the
  deadline (late ack beats stampede re-route), and past the
  window ownership moves to the next untried channel in
  learned/heuristic order, then human, then a defined
  `terminal_unacknowledged` -- never a re-send to an owner who
  already ignored it (a reminder is not escalation), never back
  to the voice loop that exhausted its budget.
  `learned_starting_budget` closes the loop across sessions: a
  slot that exhausted voice and escalated twice starts on its
  proven channel (voice budget 0) when that channel has >=2
  acknowledged wins, keeps exactly one voice try without channel
  evidence, and caller-requested/risk escalations never count
  (caller preference is not voice failure); unacknowledged
  escalations count as voice failures but supply no channel
  evidence. Wired into `readback_next_action(outcomes=...)`,
  tool packet+elapsed_seconds / outcomes+starting_budget routes,
  CLI `readback --elapsed-seconds --tried-channels`, example 20.
  Tests 353 -> 370.
- **Escalation outcome loop** (`readback.escalation_outcome` /
  `record_escalation_outcome` / `learned_channel_order`, journal
  `escalations` table): a packet nobody picked up is not a
  handoff. Each escalation now journals which channel/human got
  it, whether they acknowledged it, whether the slot resolved,
  and which packet fields they re-asked anyway -- sliced by
  reason, because policy re-verification and a value corrected
  mid-transfer are not packet failures; only avoidable repeats
  count against handoff quality (repeat-ask rate over
  acknowledged handoffs, None never fake 0 with no data).
  Re-asking a field the packet never carried raises: a missing
  field is not a repeat. Channel routing learns per slot/scheme
  with Beta shrinkage, but only >=2 acknowledged resolutions may
  outrank the failure-kind heuristic -- one lucky success is an
  anecdote; unacknowledged packets credit/debit nobody, and
  resolution without acknowledgement never credits the channel.
  `escalation_packet(outcomes=...)` applies the learned order,
  tool packet+outcome / outcomes routes, CLI
  `readback --outcome-channel --resolved --db`, example 19.
  Tests 336 -> 353.
- **Test-suite stdout hygiene** (maintenance): CLI tests captured
  stdout instead of leaking 102 lines of doctor/voice JSON into the
  test run, and now assert the actual payload (bad_json error,
  adapters present, NON-COMMERCIAL voice flag) instead of only the
  exit code. Suite output is clean; 336 tests unchanged.
- **Escalation context packet** (`readback.escalation_packet` /
  `splice_refused_entry`): escalating without context is a cold
  transfer -- the human starts from zero and the caller repeats
  everything, which is what makes handoffs hated. When the
  read-back budget escalates (or immediately on
  `trigger="caller_requested"`/`"risk"` -- never make a caller ask
  twice), the packet carries slot/scheme/stakes, offered readings,
  the caller's own productions and verdicts, localised reask
  groups/positions, a one-line whisper, and an explicit
  `do_not_reask` list. Two inventions: menu-proof handoff --
  eliminated readings and repair suspects travel as counts only,
  never contents, so the packet cannot be read aloud as options;
  and failure-kind diagnosis -- silence twice = dead voice channel
  (type/show first), impossible values twice = hard-to-say value
  (keypad/type first), same budget, different next channel.
  Refuses before budget exhaustion and after a success; splice
  refusals now count into the same per-slot budget. Tool
  `senses_identifier_readback` plan+history route, CLI
  `readback --packet --history-json`, example 18. Tests 321 -> 336.
- **Read-back budget + E-set targeted re-ask**
  (`readback.readback_next_action` / `eset_reask_positions` /
  `splice_identifier_positions`): a verify loop that repeats the
  same voice prompt is how callers quit. Per slot/step (counter
  resets on success): one failure earns one retry with a changed,
  narrower strategy (shorter prompt / localised group / E-set
  positions only -- never verbatim), a second failure escalates
  channel (type / show / keypad in caller order, prompt None so
  the voice loop cannot continue by accident; no channel = human
  handoff with context). An impossible production differing from
  the closest offered reading only at E-set letters (B C D E G P
  T V Z, the near-homophone class) now localises to
  `reask_positions` (contents never spoken); re-producing only
  those positions in NATO splices into the PRIOR production --
  never the offered reading -- and stays checksum-gated. Tool
  `senses_identifier_readback` gains history + positions routes,
  CLI `readback --history-json`, example 17. Tests 305 -> 321.
- **Chunked identifier read-back** (`readback.identifier_chunks` /
  `chunked_identifier_words` / `splice_identifier_group`): a flat
  22-character IBAN production makes one omission shift everything
  and forces a whole restart. Long identifiers (IBAN / >=20 chars)
  are now spoken and produced in printed groups of four -- the
  boundary matches the unit the human is looking at (ISO 13616
  human-readable form), even though lab position recall peaks at
  threes -- with a 'next' boundary echo. A wrong-length group is
  `group_length_mismatch`, localised before any checksum gate; a
  checksum-failing production names only the differing group(s)
  (`reask_groups`, contents never spoken -- naming contents would
  be a menu). Re-producing one group splices into the PRIOR
  production (never into the offered reading, which would confirm
  groups nobody produced), refuses multi-group differences, and
  stays checksum-gated. Short identifiers (ISBN-13) stay flat.
  Tool `senses_identifier_readback` gains the splice route,
  example 16. Tests 288 -> 305.
- **Identifier outcome loop** (`readback.plan_identifier_readback` /
  `parse_identifier_reply` / `apply_identifier_readback`): fusion
  could eliminate an impossible identifier but nothing closed the
  circuit. Now the survivor (or well-formed rivals) is spoken
  character by character -- letters as NATO words, digits as digit
  words, because alphanumeric capture is all-or-nothing (98.4%
  word accuracy, 81.7% whole-identifier, SNuC) and E-set letters
  (B C D E G P T V Z) are near-homophones. Eliminated readings and
  repair suspects are NEVER spoken in the prompt: offering an
  impossible value invites yes-bias, offering a suspect turns a
  guess into a menu. A checksum failure offers nothing and asks
  for the whole identifier produced. Produced values are gated by
  their own checksum: producing an eliminated or checksum-failing
  value is `impossible_produced` and journals nothing (the human
  may have misspoken; sources are not refuted by an impossible
  value); a produced value matching an un-offered repair suspect
  counts as correction by production, not menu pick. Confirmed
  credits the winner and refutes rival/eliminated sources;
  corrected refutes everyone; yes/roger/bare letter names and
  fragments are inconclusive. Identifier conflicts now carry
  `scheme`. Tool `senses_identifier_readback` (17 tools), CLI
  `readback --identifier`, example 15. Tests 269 -> 288.
- **Identifier slots in fusion** (`checkdigit.extract_identifier_slots`,
  `fusion._identifier_claims`): identifiers were skipped as
  arithmetic, so a misread ISBN flowed through unchecked. Now
  label-anchored readings (ISBN/IBAN/EAN/GTIN/UPC/barcode, written
  grouped/hyphenated or spoken digit-by-digit; shape alone never
  assigns a scheme -- a bare 13-digit string could be ISBN, EAN or
  neither) are checksum-checked inside `fuse()`. Independent
  agreement on a well-formed identifier emits
  `identifier_slot_agreement` routing can accept (well-formed only,
  never confirmed real); agreement on an impossible one conflicts
  with the checksum channel itself, repair suspects named, never
  auto-applied; disagreement emits an
  `identifier_checksum_tiebreak` survivor plus a touching conflict,
  so routing verifies -- elimination is not confirmation; two
  well-formed rivals conflict because the checksum cannot decide.
  ISBN-13 also checks the 978/979 Bookland prefix (a passing GS1
  checksum outside it is a barcode, not an ISBN). Single bad
  reading conflicts, single good reading stays quiet, same-source
  agreement earns nothing. Example 14. Tests 257 -> 269.
- **Verhoeff/Damm schemes + identifier repair suspects**
  (`checkdigit.py`): group-table check digits (Verhoeff D5 --
  Aadhaar/SNOMED CT; Damm quasigroup) join Luhn/GS1/ISBN/IBAN,
  catching every single-digit error and every adjacent
  transposition including Luhn's 09<->90 blind spot, plus most
  twin/jump errors weighted sums miss entirely (still ~1/10
  false pass -- which typos they notice differs, not how often a
  random string passes). Invented combination: `identifier_repair`
  names suspects, never corrections -- a single `?` erasure fill
  is labelled reconstructed-not-read and an erasure at a check
  position is refused (filling the check character proves
  nothing about the payload and mints a well-formed number from
  a fragment); adjacent-transposition and OCR glyph-confusion
  (8/6, 1/7...) suspects are listed beside
  `unrestricted_substitutions`, the count of all single-digit
  fixes that pass, so when mod-10 cannot localise the error
  (13 fixes for one failing ISBN-13; IBAN mod-97: <=2) the
  output says so instead of dressing suspects as the answer.
  A valid reading gets no repair. Tool `senses_identifier_check`
  repair=true, CLI `check-id --repair`, example 13.
  Tests 242 -> 255.
- **CI runs every dependency-free example** (maintenance): examples
  05-12 shipped without ever running in CI and could rot silently;
  the test job now runs them all (02 needs the [documents] extra and
  already runs in the documents job). New numbered examples are
  covered automatically.
- **Check digits + read-back outcomes auto-journaled**
  (`checkdigit.py`, `readback.apply_readback`): identifiers carry
  a checksum of themselves, a third encoding channel beside the
  senses and the human. `identifier_check` validates Luhn / GS1 /
  ISBN-10 / ISBN-13 / IBAN MOD 97-10 with each scheme's blind
  spots and false-pass rate named (Luhn 09<->90 slips, ~1/10;
  IBAN ~1/97, country length unchecked and listed); malformed
  shape raises instead of posing as a checksum failure, and no
  check digit is ever computed for a fragment. Invented
  combination: `checksum_tiebreak` eliminates readings that fail
  their own checksum (they cannot be the issued identifier) but
  confirms nothing -- a survivor is well-formed only, capped
  evidence like reconcile's printed redundancy, read-back still
  decides. And `apply_readback(journal, plan, reply, sources)`
  closes the loop run #11 left open: confirmed credits the
  winning source and refutes losing-only sources (a source on
  both sides kept candidate-set ambiguity open -- candidates are
  not assertions, never debited for its own alternative),
  corrected refutes everyone and verifies nobody, inconclusive
  records nothing. Tool `senses_identifier_check` (16 tools),
  `senses_readback` sources+journal_path, CLI `check-id` and
  `readback --sources-json --db`, example 12. Tests 230 -> 242.
- **Read-back confirmation** (`readback.py`): fusion could say
  *verify* but not how. Encoding-switch protocol from voice-UI +
  aviation readback research: candidate readings are spoken
  digit-by-digit ("five zero", never "fifty" -- fifteen/fifty
  differ by one fragile syllable) and the human must *produce*
  the digits; there is no "is that right?" to yes-bias through,
  and "yes"/"roger"/a bare cardinal confirm nothing because the
  confirmation channel must differ from the error channel. A
  correction is the full digit sequence (restart-whole, never a
  one-digit patch) and maps to a refuted journal outcome, a
  confirmed reading to verified, so credibility learns from
  read-backs. Exact pinned agreement at low/normal stakes stays
  implicit; ambiguity/near agreement/teen-tens suspect/high
  stakes force explicit. Tool `senses_readback` (15 tools), CLI
  `readback`, example 11. Tests 217 -> 230.
- **Numeric slot agreement** (`fusion.py`): agreement is now a claim
  routing can accept, not just the absence of a conflict. Independent
  senses agreeing on a labelled slot (OCR "Total 50" + speech "fifty")
  emit `numeric_slot_agreement` scored by discounted noisy-OR, with
  invented guards from consensus-agreement research: agreement needs
  >=2 modalities AND >=2 sources (correlated witnesses are one
  witness repeated); shared ambiguity is not agreement -- "1,234"
  seen and read, both unsure between 1234 and 1.234, verifies and
  claims no value (`readings` listed, `value: null`); each supporter
  is discounted by 1/len(candidates), so one-sided ambiguity
  ("one fifty" vs OCR 150) scores below exact agreement with the
  alternative named; near agreement (1000 vs 1001) claims a
  `value_range`, never a picked value, and verifies; a third sense
  objecting still blocks acceptance via the touching conflict.
  Example 10. Tests 202 -> 217.
- **Spoken number words** (`conflicts.py`): ASR writes "fifty", OCR
  writes "15" -- now the same labelled slot. English cardinal
  grammar (units/teens/tens/hundred/scales/point/minus, "a hundred",
  hyphenated, label-after-value "fifty dollars total", money cents
  tail "forty seven dollars fifty" = 47.50) joins the candidate-set
  machinery: grouping ambiguity "one fifty" keeps {150, 1.5} exactly
  like separator ambiguity "1,234", a bare digit string ("five five
  five") is an identifier and skipped, ordinals refused, identifier
  slots skipped. New likely cause `teen_tens_confusion_suspect`
  (fifteen/fifty -- the fragile-final-syllable ASR error) when a
  spoken value meets its teen/tens twin. Exported
  `spoken_number_candidates()`, example 09. Tests 189 -> 202.
- **Arithmetic reconciliation** (`reconcile.py`): the document checks
  itself. An invoice carries a checksum of itself -- qty x unit_price
  per line, lines sum to subtotal (tolerance bounded by line count),
  subtotal - discount + tax + shipping + other = total, tax vs the
  stated rate on the discounted base, total - payments = amount due
  -- in integer cents via Decimal, so float noise never fakes a pass
  or a failure. Invented combination: residual diagnosis (the gap
  names the fault -- residual equal to a line amount =
  dropped/duplicated line suspect, residual == -tax = subtotal taken
  as total, == discount = discount not applied, tax on the
  pre-discount base, residual near rate/(1+rate) of the line sum =
  tax-inclusive lines), every field an equation touches is listed in
  `fields_to_verify` (the wrong one is unknown), and passing is
  labelled printed redundancy, never independent corroboration.
  Separator ambiguity refused (`1,234` raises; `1,234.56` and
  `1.234,56` both parse), >2 decimals raises instead of rounding,
  parentheses are negatives, missing fields skip equations and are
  listed, never filled in. Wired tool `senses_reconcile` (14 tools,
  bad invoice = error data), CLI `reconcile` (exit 1 on failed),
  example 08. Tests 174 -> 189.
- **Journal-driven source credibility** (`credibility.py`): fusion no
  longer judges every session cold. Replaying the journal,
  corroboration claims credit their sources, conflict claims debit
  them, and explicit verified/refuted outcomes (`journal
  outcome`, tool `senses_record_outcome`, new `outcomes` table)
  count as ground truth with refuted costing 2x. Invented
  combination: discount-only Beta(2,2) credibility -- shrinkage
  keeps cold start neutral (discount exactly 1.0), a perfect record
  never boosts a source above its own claimed confidence
  (agreement history is not calibration), a repeat offender is
  muted toward a 0.4 floor but never silenced. Guards: agreement
  counts only across >=2 distinct sources and modalities
  (self-agreement / correlated-bloc earns nothing), per-session
  credit/debit capped at 1.0 (one busy or farmed session cannot
  manufacture reputation), evidence decays with a 30-day half-life
  so a fixed model re-earns standing. A conflict debits both sides
  (fusion cannot know who was wrong; agreement history offsets the
  innocent). Wired `fuse(credibility=...)` (discount >1 rejected,
  never clamped; `credibility_applied` in output), journal
  `credibility()`, tools `senses_credibility` /
  `senses_record_outcome` (13 tools), CLI `journal
  credibility|outcome`, example 07. Tests 155 -> 174.
- **Maintenance: error paths are data, never tracebacks or silence.**
  `dispatch()` names missing required arguments from the published
  schema (was a bare `"'text'"` KeyError hint), rejects non-object
  args and non-list `senses_fuse` events with a clear hint; CLI
  `tool` with malformed JSON prints `bad_json` and exits 1 (was a
  traceback), and exits 1 on any tool error. `route_claims()`
  validates stakes even with zero claims, so a typo'd stakes value
  can no longer pass silently when fusion finds nothing to route.
  README status test count corrected (133 -> 155). Tests 151 -> 155.
- **Numeric slot conflicts** (`find_conflicts()` /
  `extract_numeric_slots()` / `number_candidates()` in
  `conflicts.py`): two senses reading different numbers for the
  same labelled slot (OCR "Total 4,900 DZD" vs document "Total 490
  DZD") now flag `numeric_slot_mismatch` with a named likely cause
  -- decimal shift, sign flip (dropped accounting parentheses),
  digit transposition, glyph-confusion suspect (8/6, 1/7...) --
  severity capped by the weaker side, contradiction scaled by
  magnitude ratio. Parsing never guesses a separator: "1,234"
  keeps both candidate readings {1234, 1.234} and senses conflict
  only when candidate sets are disjoint, so 1,234.56 vs 1.234,56
  agree instead of false-conflicting. Identifiers (leading-zero /
  long digit strings, invoice/phone slots), dates, versions and
  different units (50 kg vs 50 g) are skipped, never corrected
  silently. A numeric pair replaces the vaguer seen-vs-heard flag
  for the same events. Example 06. Tests 133 -> 151.
- **Semantic turn-taking** (`turntaking.py`): fixed silence
  thresholds either cut off thinking pauses or make every turn
  sluggish, so `assess_turn()` reads the partial transcript --
  terminal punctuation / closing words commit after 250 ms of
  silence, dangling conjunction/preposition/auxiliary, trailing
  filler, comma, ellipsis or unbalanced quote waits 1600 ms,
  uncertain takes the classic 800 ms, `eagerness`
  (low/normal/high) scales the ladder. A lone backchannel
  ("uh-huh") is flagged and does not steal the turn; an
  abbreviation period ("Dr.") is uncertain, not complete; object
  pronouns ("send it") are not dangling. Deterministic stdlib
  cues, every verdict carries its reasons, scores are a heuristic
  not a probability. English cues only: non-Latin text returns
  `uncertain`/`language_not_covered` instead of guessing (the
  documented language-bias failure of semantic VAD). Wired as
  tool `senses_turn_check` (bad eagerness = error data), CLI
  `turn`, example 05. Tests 117 -> 133.
- **Live trust guard for streaming ears** (`guard_transcript()` /
  `repetition_report()` in `streaming.py`): every utterance now
  closes with an accept/verify/abstain decision at the caller's
  stakes, not just words. The segment's VAD window corroborates or
  contradicts its transcript through fusion (corroboration +
  conflicts + routing), a deterministic repetition-loop detector
  (long transcript, mostly repeated tokens / one trigram recurring)
  vetoes acceptance even when VAD agrees -- the looped-hallucination
  case -- and VAD's lift on transcript trust is capped (it confirms
  someone spoke, not the wording), so a low-confidence mumble cannot
  accept on VAD strength. Empty transcript over voice = verify.
  Wired into `listen_stream` (`guard` per transcript), pipeline
  (`guards`), tool `senses_stream_listen` (`stakes` arg, bad stakes
  = error data), CLI `stream --stakes`, example 04. Tests 108 -> 117.
- **PyPI publish workflow** (`.github/workflows/publish.yml`):
  Trusted Publishing via OIDC on GitHub Release only, build and
  publish jobs split so only publish holds `id-token: write`, no
  token stored. Not yet published: needs the one-time PyPI pending
  publisher (steps in the workflow header); until then PyPI
  rejects the token and nothing uploads. No listing claimed.
- **Trust routing** (`routing.py`): selective prediction over fused
  claims. Every corroboration claim routes to `accept` / `verify` /
  `abstain`: accept needs >= 2 independent senses clearing a
  cost-derived bar (`1 - verify_cost/error_cost`, stakes presets
  low/normal/high/critical) and no severe conflict touching its
  events; the abstention band verifies instead of guessing.
  `fuse(..., stakes=...)` + `senses_fuse` stakes arg, summary counts,
  `evaluate_routing()` coverage vs selective-risk for tuning bars on
  labeled data. Scores stay a heuristic, not calibrated probability.
  Tests 96 -> 108.
## 2026-12-26 — v0.7.0 (streaming ears + corroboration + conflicts)
- **Streaming ears** (`streaming.py`, tool `senses_stream_listen`,
  CLI `stream FILE [--transcribe]`, example 04): feed 16-bit PCM in
  arbitrary chunks, each utterance closes the moment the speaker
  pauses — adaptive noise floor learned from quiet frames, 0.15 s
  pre-roll so Whisper hears the first syllable, 0.45 s hangover so a
  breath does not split a sentence, clicks dropped, monologues cut
  at 30 s. Results are identical whatever the chunk size (proven at
  10/37/100/333/1000 ms). `--transcribe` runs Whisper per closed
  segment with timestamps shifted onto the stream timeline; missing
  Whisper returns the real segments plus an install hint, never a
  fabricated transcript. Source honestly labeled
  `streaming-energy-vad`. Tests 83 -> 96.
- **Corroboration-weighted fusion** (`fusion.py`): where independent
  senses agree — OCR text on a detected object, speech inside a VAD
  window, seen/heard text literally in a read document, same text seen
  and heard — `fuse()` now emits ranked `corroboration` claims scored
  by discounted noisy-OR over modalities (link weight discounts
  partial overlap; only the strongest event per modality counts, so
  repeating one sense never inflates a claim). Summary gains
  `corroborated_claims` / `strongest_claim`. A transparent routing
  heuristic, explicitly not a calibrated probability. Tests 59 -> 68.
- **Conflict claims** (`conflicts.py`, maintenance): corroboration's
  mirror — independent senses *disagreeing* are flagged with severity
  capped by the weaker side (conflict requires confidence):
  speech without voice, voice without speech, seen-vs-heard mismatch,
  same-slot OCR text. Tests 68 -> 83.
- **VAD errors are data, not tracebacks**: `senses_vad` / `cli vad` on a
  missing file now returns `audio_not_found`, on a non-WAV file
  `audio_unreadable` with an install hint (exit 1, clean JSON) —
  matching `senses_read_document`. Tests 57 -> 59.
## 2026-12-26 — v0.6.0 (muscle: proven end-to-end)
- **Document sense proven, not claimed**: committed real fixtures
  (tests/fixtures/invoice.html/.docx/.pdf, generated by
  scripts/make_fixtures.py, stdlib only) convert for real through
  MarkItDown — HTML table, DOCX heading, PDF text layer all yield
  "Total: 4,900 DZD". New CI `documents` job installs the extra so
  the conversion tests run in CI instead of skipping.
- **Documents into journal/fusion**: `Senses.read_document()` fuses
  the TEXT event, journals it when configured, and fusion now grounds
  OCR/speech text that literally appears in a read document
  (`document_links`, exact normalized match) with `documents` /
  `document_text` in the summary. Tool + CLI: `read FILE --db DB
  --session S [--json]`, dispatch args `journal_path`/`session`;
  replay re-fuses the stored document session.
- **Energy VAD fallback** (`adapters/ears.py`): stdlib frame-RMS
  voice-activity over 16-bit PCM WAV, adaptive noise-floor threshold,
  source honestly labeled `energy-vad-stdlib`. New `senses_vad` tool
  + CLI `vad FILE` (Silero ONNX when installed, fallback otherwise).
  Proven on the committed tone.wav fixture (finds 0.99–2.01 s).
- **Benchmarks measured** (scripts/benchmark.py -> docs/BENCHMARKS.md,
  shared 4-vCPU VM, medians): fusion 300 events 4.63 ms, journal
  replay 7.89 ms, energy VAD 3 s WAV 2.48 ms, DOCX read 22.02 ms.
  Model-backed senses not measured = not published.
- **Examples** 01_fusion / 02_read_and_replay / 03_mcp_client, each
  verified by running; 01+03 also run in CI.
- **Packaging**: complete pyproject metadata (keywords, classifiers,
  URLs), `--version`, clean-venv `pip install .` + `siraj-senses`
  console script verified. Tests 50 -> 57 (core: 54 pass + 3 skip;
  with [documents]: 57/57).
## 2026-12-26 — v0.5.0 (document-reading sense)
- **MarkItDown integrated** (`adapters/documents.py`, tool
  `senses_read_document`, CLI `read FILE`): local PDF/Word/PowerPoint/
  Excel/HTML/CSV/EPUB/... -> Markdown for the fusion brain, returned
  with a TEXT SenseEvent. Audited first (docs/AUDIT.md):
  SAFE-WITH-CAUTION, every caution gated — URLs refused (no fetching/
  SSRF), Azure/LLM cloud never enabled and excluded from the new
  `[documents]` extra, audio refused (upstream sends it to Google's
  speech API), plugins + exiftool subprocess disabled, 25 MiB cap,
  missing package = install hint, never fake Markdown.
- Registry/doctor now lists seven audited upstreams. Tests 42 -> 50
  (gates, cloud-off factory proof, install-hint path; real conversion
  test runs where the [documents] extra is installed).
## 2026-12-26 — v0.4.0 (daily evolution #3)
- **MCP stdio server** (`mcp_server.py`, CLI `mcp`): JSON-RPC 2.0 over
  stdin/stdout wrapping `tools.dispatch` — `initialize` (protocol
  negotiation + serverInfo), `tools/list`, `tools/call` (text +
  structuredContent, tool errors as `isError` results carrying the
  dispatcher's honest hint), `ping`. Notifications get no reply;
  parse/invalid/method/params errors are JSON-RPC errors; garbage
  input is answered, never crashes the loop. Any MCP client can now
  use the senses without in-process imports.
- Tests 28 -> 42 (in-process handle() paths + stdio loop surviving
  garbage + subprocess smoke test through the real CLI).
  No new dependencies.
## 2026-12-25 — v0.3.0 (daily evolution #2)
- **Piper voice manager** (`voices.py`): discovers local voices
  (`.onnx` + `.onnx.json` config + `MODEL_CARD`, real Piper layout),
  parses language/sample-rate/speakers, and classifies each voice's own
  license — commercial allowed / excluded / unknown, with the deciding
  MODEL_CARD line kept as evidence. Non-commercial wording anywhere in
  the card wins over permissive mentions; unknown is never guessed.
- **License enforced, not claimed**: `PiperMouth.speak_to_wav(...,
  commercial=True)` and `senses_speak` now read the card and refuse
  non-commercial or unknown-license voices *before* Piper loads —
  `license_checked=true` alone no longer opens the gate. New
  `senses_voices` tool + CLI `voices DIR...` verdict table.
- Tests 20 -> 28 (real on-disk voice fixtures, gate-order proof).
  No new dependencies.
## 2026-12-24 — v0.2.0 (daily evolution #1)
- **Event journal + replay** (`journal.py`): SQLite store for every
  SenseEvent, sessions, modality/time queries, JSONL export, and replay
  that re-fuses a stored session through the brain — senses now remember.
  `Senses(journal=...)` records look/listen automatically; CLI
  `journal record|sessions|replay`.
- **Agent tool schema (MCP-shaped)** (`tools.py`): senses_look / listen /
  speak / fuse / doctor / replay with JSON-Schema inputs + in-process
  dispatcher; CLI `tools` and `tool NAME '{...}'`. Missing model returns
  an install hint, never a fake result; speak is gated on
  `license_checked=true` (Piper per-voice MODEL_CARD).
- **Eyes grounding fixed end-to-end**: PaddleOCR pixel boxes are normalized
  into YOLO's 0..1 space using a new stdlib image-header parser
  (`imaging.py`: PNG/JPEG/GIF/BMP/WebP, no Pillow). Fusion refuses to
  ground un-normalized pixel boxes instead of linking them wrong.
- CLI `serve` wired to the localhost-only API. Tests 6 -> 20 (real PNG
  fixture, journal persistence/replay, tool gates). No new dependencies.
## 2026-12-24 — v0.1.0
- Born: fusion brain, audited adapter registry (4/6 audits complete),
  safety gates (voice consent, localhost-only, traversal guard), CLI
  doctor/fuse/demo, localhost API, tests, CI, daily-evolution schedule.
