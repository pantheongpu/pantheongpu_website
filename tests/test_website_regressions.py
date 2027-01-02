import json
import os
import importlib.util
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from website_utils.generate_web_data import main as generate_web_data


ROOT = Path(__file__).resolve().parents[1]
import sys  # noqa: E402
sys.path.insert(0, str(ROOT / "website_utils"))


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def test_benchmark_page_does_not_load_table_script_twice():
    benchmarks = read("docs/benchmarks.md")

    assert "tables.js" not in benchmarks


def test_site_includes_crawler_and_social_discovery_metadata():
    mkdocs = read("mkdocs.yml")
    robots = read("docs/robots.txt")
    template = read("overrides/main.html")

    assert "custom_dir: overrides" in mkdocs
    assert "Sitemap: https://pantheongpu.com/sitemap.xml" in robots
    assert 'property="og:title"' in template
    assert 'name="twitter:card"' in template
    assert '"@type": "SoftwareApplication"' in template


def test_benchmark_script_is_scoped_to_benchmark_page():
    tables_js = read("docs/js/tables.js")

    assert 'document.getElementById("benchmarkTable")' in tables_js
    assert "if (!table) return;" in tables_js
    assert "getBenchmarkAssetUrl" in tables_js


def test_chart_script_only_fetches_when_chart_targets_exist():
    charts_js = read("docs/js/charts.js")
    benchmarks = read("docs/benchmarks.md")
    comparisons = read("docs/benchmark-comparisons.md")

    assert 'elementId: "chart-memory-read"' in charts_js
    assert 'elementId: "chart-memory"' in charts_js
    assert 'elementId: "chart-pcie"' in charts_js
    assert 'elementId: "chart-p2p"' not in charts_js
    assert 'elementId: "chart-tensor"' in charts_js
    assert 'elementId: "chart-fp64"' in charts_js
    assert 'elementId: "chart-integer"' in charts_js
    assert 'elementId: "chart-mma"' in charts_js
    assert 'elementId: "chart-rt"' in charts_js
    assert 'elementId: "chart-scheduler"' in charts_js
    assert "BENCHMARK_CHARTS.some" in charts_js
    assert "getChartAssetUrl" in charts_js
    assert 'id="chart-memory-read"' not in benchmarks
    assert 'id="chart-memory"' not in benchmarks
    assert "benchmark-comparisons.md" in benchmarks
    assert 'id="chart-memory-read"' in comparisons
    assert 'id="chart-memory"' in comparisons
    assert 'id="chart-pcie"' in comparisons
    assert 'id="chart-p2p"' not in comparisons
    assert 'id="chart-tensor"' not in benchmarks
    assert 'id="chart-fp64"' not in benchmarks
    assert 'id="chart-tensor"' in comparisons
    assert 'id="chart-fp64"' in comparisons
    assert 'id="chart-integer"' in comparisons
    assert 'id="chart-mma"' in comparisons
    assert 'id="chart-rt"' in comparisons
    assert 'id="chart-scheduler"' in comparisons


def test_charts_use_a_vendored_versioned_dependency():
    mkdocs = read("mkdocs.yml")
    apexcharts = ROOT / "docs/js/apexcharts.min.js"

    # Vendored, but no longer on every page: 245 KB of charting library was
    # shipped to 62 pages that draw no chart. The two chart scripts load it
    # themselves, from the same directory, only when a chart element exists.
    assert "- js/apexcharts.min.js" not in mkdocs
    assert "cdn.jsdelivr.net/npm/apexcharts" not in mkdocs
    assert apexcharts.exists()
    assert apexcharts.stat().st_size > 500_000
    for script in ("docs/js/charts.js", "docs/js/gpu-history.js"):
        assert 'new URL("apexcharts.min.js"' in read(script), script
        assert "function ensureApexCharts" in read(script), script


def test_test_documentation_index_places_ai_category_last():
    tests_index = read("docs/tests/index.md")

    assert "## AI & ML" in tests_index
    assert tests_index.index("## AI & ML") > tests_index.index("## Interconnect & Architecture")
    assert "**Vision Encoder**](vision_encoder.md)" in tests_index


def test_all_reduce_is_documented_in_the_interconnect_navigation():
    nav = read("mkdocs.yml")
    tests_index = read("docs/tests/index.md")
    test_page = read("docs/tests/all_reduce.md")

    assert "- All-Reduce: tests/all_reduce.md" in nav
    assert "**All-Reduce**](all_reduce.md)" in tests_index
    assert "host-staged fallback" in test_page
    assert "--inject_error" in test_page


def test_performance_comparisons_are_nested_under_benchmarks_nav():
    mkdocs = read("mkdocs.yml")

    assert "  - Benchmarks:" in mkdocs
    assert "    - Live Benchmarks: benchmarks.md" in mkdocs
    assert "    - Comparisons: benchmark-comparisons.md" in mkdocs
    assert "    - Methodology: methodology.md" in mkdocs


def test_benchmarks_support_shareable_filtered_views_and_document_methodology():
    benchmarks = read("docs/benchmarks.md")
    tables_js = read("docs/js/tables.js")
    methodology = read("docs/methodology.md")

    assert 'id="benchmarkShareButton"' in benchmarks
    assert "copyBenchmarkLink" in tables_js
    assert "URLSearchParams" in tables_js
    assert "syncFilterUrl" in tables_js
    assert "trackBenchmarkEvent" in tables_js
    assert '"benchmark_export"' in tables_js
    assert '"benchmark_share"' in tables_js
    assert "# Benchmark Methodology" in methodology
    assert "Pantheon results are workload-specific measurements" in methodology
    assert "--verify" in methodology
    assert "--profile" in methodology


def test_home_offers_both_products_and_community_paths():
    home = read("docs/index.md")
    community = read("docs/community.md")

    assert "GPU health and performance validation for AI infrastructure" in home
    assert 'href="pantest/"' in home
    assert "Get Pantest, the GPU Memory Test" in home
    assert "Member of NVIDIA Inception" in home
    assert "template=benchmark-submission.yml" in community
    assert "template=hardware-regression.yml" in community


def test_performance_pages_disclose_data_provenance():
    benchmarks = read("docs/benchmarks.md")
    comparisons = read("docs/benchmark-comparisons.md")

    for page in (benchmarks, comparisons):
        assert '!!! note "Data provenance"' in page
        assert "third-party cloud and community systems" in page
        assert "Vast.ai and RunPod" in page
        assert "not collected, certified, or endorsed by NVIDIA, AMD, or their employees" in page


def test_research_reports_page_is_available():
    mkdocs = read("mkdocs.yml")
    reports = read("docs/reports.md")
    article = read("docs/reports/silicon-segregation.md")
    tensor_article = read("docs/reports/tensor-lineage.md")

    assert "\n    - Research:\n" in mkdocs, "Research is a section of the Community tab"
    assert "      - Overview: reports.md" in mkdocs
    assert '      - "Silicon Segregation": reports/silicon-segregation.md' in mkdocs
    assert '      - "Tracing the Tensor Lineage": reports/tensor-lineage.md' in mkdocs
    assert "# Research & Reports" in reports
    assert "Long-form analysis, papers, benchmark notes" in reports
    assert "## Featured" in reports
    assert "## Archive" in reports
    assert "## Suggested Report Format" in reports
    assert "Silicon Segregation" in reports
    assert "Tracing the Tensor Lineage" in reports
    assert "# Silicon Segregation: What Low-Level Telemetry Reveals About Enterprise vs. Consumer GPUs" in article
    assert "By Saqib Khan" in article
    assert "https://www.linkedin.com/in/saqib-khan-2a0ab164/" in article
    assert "## 1. The FP64 Chasm: Artificial Silicon Fusing" in article
    assert article.count('class="report-figure"') >= 3
    assert article.count('class="report-chart-svg"') >= 3
    assert "FP64 throughput exposes the enterprise precision unlock." in article
    assert "FP64 Throughput (TFLOPS)" in article
    assert "publishes public binary releases" in article
    assert "fully open-source" not in article
    assert "## The Takeaway" in article
    assert "https://pantheongpu.com/" in article
    assert "# Tracing the Tensor Lineage: How Ampere, Hopper, and Blackwell Scale at the Silicon Level" in tensor_article
    assert "By Saqib Khan" in tensor_article
    assert "https://www.linkedin.com/in/saqib-khan-2a0ab164/" in tensor_article
    assert "## 1. The Tensor Core Explosion and Plateau" in tensor_article
    assert tensor_article.count('class="report-figure"') >= 3
    assert tensor_article.count('class="report-chart-svg"') >= 3
    assert "Atomic throughput is where Blackwell's cache fabric makes the biggest jump." in tensor_article
    assert "Atomic Throughput (MAPS)" in tensor_article
    assert "## 5. Thermal Density and the Death of Air Cooling" in tensor_article
    assert "572,143 MAPS" in tensor_article
    assert "https://pantheongpu.com/" in tensor_article


def test_benchmark_charts_follow_table_filters_and_expected_units():
    charts_js = read("docs/js/charts.js")
    tables_js = read("docs/js/tables.js")

    assert "window.renderBenchmarkCharts = renderBenchmarkCharts" in charts_js
    assert 'window.renderBenchmarkCharts(filtered)' in tables_js
    assert 'testName: "memory_read_agg"' in charts_js
    assert 'testName: "memory_write_agg"' in charts_js
    assert 'testName: "pcie_bandwidth"' in charts_js
    assert 'testName: "p2p_thrasher"' not in charts_js
    assert 'testName: "tensor_virus"' in charts_js
    assert 'testName: "fp64_virus"' in charts_js
    assert 'testName: "int_virus"' in charts_js
    assert 'testName: "mma_virus"' in charts_js
    assert 'testName: "rt_virus"' in charts_js
    assert 'testName: "scheduler"' in charts_js
    assert 'title: "Memory Read Bandwidth"' in charts_js
    assert 'title: "Memory Write Bandwidth"' in charts_js
    assert 'title: "PCIe Bandwidth"' in charts_js
    assert 'title: "Ray Tracing Throughput"' in charts_js
    assert "d.unit === expectedUnit" in charts_js
    assert "chart-empty" in charts_js
    assert "chart-container--empty" in charts_js
    assert "Best reported result per GPU" in charts_js
    assert "sort((a, b) => b[1] - a[1])" in charts_js
    assert "dataLabels" in charts_js
    assert "enabled: true" in charts_js
    assert "formatter: value => `${formatChartValue(value)}${unit ? ` ${unit}` : \"\"}`" in charts_js
    assert "offsetX: 8" in charts_js
    assert "textAnchor: 'start'" in charts_js
    assert "background: {" not in charts_js
    assert 'const compact = window.matchMedia("(max-width: 600px)").matches;' in charts_js
    assert "maxWidth: compact ? 112 : 180" in charts_js
    assert "right: compact ? 52 : 96" in charts_js
    assert "chartThemeObserver" in charts_js
    assert 'document.body.getAttribute("data-md-color-scheme")' in charts_js
    assert "chartThemeObserver.observe(document.body" in charts_js


def test_throughput_formatting_uses_row_unit_not_hardcoded_bandwidth():
    tables_js = read("docs/js/tables.js")

    assert 'formatMetric(val, row.unit)' in tables_js
    assert '`${val} GB/s`' not in tables_js


def test_telemetry_columns_are_available_for_new_benchmark_rows():
    tables_js = read("docs/js/tables.js")
    generator = read("website_utils/generate_web_data.py")

    for key in ("gpu_util_avg", "memory_peak", "energy_wh", "clock_min", "clock_max", "thermal_rise", "throttle_time", "throughput_variance"):
        assert ('"' + key + '"') in tables_js or ('key: "' + key + '"') in tables_js
    assert '"Avg GPU Util (%)"' in generator
    assert '"Peak Memory (MiB)"' in generator
    assert '"Energy (Wh)"' in generator
    assert '"Throughput Variance (%)"' in generator


def test_throughput_variance_is_hidden_by_default():
    tables_js = read("docs/js/tables.js")

    assert '{ key: "throughput_variance", label: "Throughput Variance", visible: false }' in tables_js


def test_comparison_charts_use_two_columns_on_desktop():
    css = read("docs/css/extra.css")

    assert "grid-template-columns: repeat(2, minmax(0, 1fr));" in css
    assert "@media (max-width: 760px)" in css


def test_benchmark_ui_uses_the_single_accent_system():
    charts_js = read("docs/js/charts.js")
    tables_js = read("docs/js/tables.js")
    modern_css = read("docs/css/modern.css")

    # Charts share one validated accent hue; per-chart colors were decoration.
    assert 'color: "#' not in charts_js
    assert "--pantheon-chart-accent" in charts_js
    assert "alignBarValueLabels" in charts_js
    assert "hideOverflowingLabels: false" in charts_js
    assert "niceAxisMax" in charts_js

    # Table cells use tokened classes, not hardcoded dark-only inline colors.
    assert "benchmark-cell-version" in tables_js
    assert "benchmark-cell-test" in tables_js
    assert '"#aaa"' not in tables_js
    assert '"#1a1a1a"' not in tables_js
    assert "compactNumber" in tables_js

    # Solid controls draw from the WCAG-checked button accent in both schemes.
    assert modern_css.count("--pantheon-accent-btn:") == 2
    assert "background: var(--pantheon-accent-btn)" in modern_css


def test_release_nav_is_generated_from_the_page_not_hardcoded():
    release_nav = read("docs/js/release-nav.js")

    # A hardcoded version list goes stale on every release: it advertised
    # v1.0.16 as current, omitted newer releases, and linked to anchors that
    # no longer existed. The nav must derive its entries from the page.
    assert "querySelectorAll" in release_nav
    assert "VERSION_PATTERN" in release_nav
    assert '"v1.0.' not in release_nav
    assert "#pantheon-v10" not in release_nav


def test_no_version_pinned_selectors_in_stylesheets():
    # `html:has(#pantheon-v1013-latest)` silently stopped matching after
    # v1.0.13, leaving the release page's sidebar rules dead.
    for sheet in ("docs/css/modern.css", "docs/css/extra.css"):
        css = read(sheet)
        assert "pantheon-v10" not in css, sheet


def test_documentation_pages_keep_the_navigation_sidebar():
    # Only the landing page hides the sidebar. Everywhere else it carries the
    # section's page list, so a page that hides it leaves a visitor no way to
    # the other pages of the section. That includes the two data pages, which
    # hid it to give their charts room; the charts do not need it.
    for page in ("docs/methodology.md", "docs/getting-started.md",
                 "docs/community.md", "docs/programs-support.md", "docs/team.md",
                 "docs/benchmark-comparisons.md", "docs/gpu-history.md", "docs/gpu-errors.md"):
        assert "hide:" not in read(page).split("# ")[0], page


def test_export_button_is_labeled_as_csv():
    benchmarks = read("docs/benchmarks.md")
    tables_js = read("docs/js/tables.js")

    assert "Export CSV" in benchmarks
    assert "Export Excel" not in benchmarks
    assert "Export to CSV" in tables_js


def test_getting_started_uses_valid_install_commands():
    getting_started = read("docs/getting-started.md")
    mkdocs = read("mkdocs.yml")

    assert "sudo pip install" not in getting_started
    assert "nvidia-cuda-toolkit (replace" not in getting_started
    assert "python3 -m venv .venv" not in getting_started
    assert "python -m pip install -r requirements.txt" not in getting_started
    # Source entrypoints belong only in the build-from-source tab. Someone who
    # installed the package must not be told to run pantheon.py. Find the
    # package block by its own markers so this does not depend on tab order,
    # which is a positioning choice and has already changed once.
    import re as _re
    package_block = _re.search(
        r'=== "Install the package"(.*?)(?=\n=== |\n## )', getting_started, _re.S)
    assert package_block, "the package-install tab should exist"
    assert "python3 pantheon.py" not in package_block.group(1)
    assert "python3 pantheon.py" in getting_started, "the source path should exist"
    assert "pantheon-tuning" not in getting_started
    assert "./pantheon --test all" not in getting_started
    assert '=== "NVIDIA CUDA"' in getting_started
    assert '=== "AMD ROCm/HIP"' in getting_started
    assert "  - pymdownx.tabbed:" in mkdocs
    assert "      alternate_style: true" in mkdocs
    assert "sudo apt-get install -y make g++" in getting_started
    assert "sudo apt-get install -y nvidia-cuda-toolkit" in getting_started
    assert "sudo apt-get install -y hipcc" in getting_started
    # The documented download must name a version that actually has a wheel
    # attached, or the install page hands the reader a 404.
    # The example pins whatever the release page calls Latest; a literal here
    # is how the page sat at 1.2.0 for two releases.
    import sync_version_strings as svs
    assert f"VERSION={svs.latest_release_version(ROOT)}" in getting_started
    assert 'wget "${BASE}/pantheon_gpu-${VERSION}-py3-none-any.whl"' in getting_started
    assert 'pipx install "./pantheon_gpu-${VERSION}-py3-none-any.whl"' in getting_started
    # The container and COPR channels are documented against the names they
    # actually publish under; a rename on either side must update this page.
    assert "ghcr.io/pantheongpu/pantheon:latest" in getting_started
    assert "dnf copr enable saqibkhanpantheongpu/pantheon-gpu" in getting_started
    assert "pantheongpu_${VERSION}_amd64.deb" not in getting_started, (
        "releases from 1.1.0 on ship no .deb")
    assert "pantheon --test baseline_metrics --duration 10" in getting_started
    assert "pantheon --test fp64_virus --duration 30 --gpu 0" in getting_started
    assert "PantheonGPU automatically detects CUDA, ROCm/HIP, or mock mode." in getting_started
    assert "pipx uninstall pantheon-gpu" in getting_started
    assert "sudo apt-get remove pantheongpu" in getting_started
    assert "curl -fsSL https://pantheongpu.com/uninstall.sh | sudo sh" in getting_started


def test_clean_uninstall_script_covers_package_portable_and_cache_files():
    uninstall = read("docs/uninstall.sh")
    container_test = read("tests/test_uninstall_in_container.sh")
    workflow = read(".github/workflows/ci.yml")

    assert "apt-get purge -y pantheongpu" in uninstall
    assert "dpkg --purge pantheongpu" in uninstall
    assert "/usr/local/bin/pantheon" in uninstall
    assert "rm -rf /opt/pantheongpu" in uninstall
    assert 'rm -rf "${cache_home}/pantheongpu"' in uninstall
    assert "SUDO_USER" in uninstall
    assert "uninstall_home=/root" in uninstall
    assert "apt-get remove -y pantheongpu" in container_test
    assert 'sh "${repo_root}/docs/uninstall.sh"' in container_test
    assert "docker run" not in container_test
    assert "uninstall-smoke:" in workflow


# Which self-hosted runner each workflow is pinned to. The org runner on
# server1 (label pantheongpu) takes the light jobs: tests, the docs build, the
# site publish and housekeeping. Jobs that pull, build or push multi-gigabyte
# images stay on the website's own runner (label pantheon-website): server1
# also carries a production database whose writers stop below 30 GB free, so
# nothing that can take tens of gigabytes may land there.
RUNNER_FOR_WORKFLOW = {
    "ci.yml": "runs-on: [self-hosted, Linux, X64, pantheongpu]",
    "deploy.yml": "runs-on: [self-hosted, Linux, X64, pantheongpu]",
    "sanitize-imports.yml": "runs-on: [self-hosted, Linux, X64, pantheongpu]",
    "prune-actions-storage.yml": "runs-on: [self-hosted, Linux, X64, pantheongpu]",
    "channel-smoke.yml": "runs-on: [self-hosted, Linux, X64, pantheon-website]",
    "mirror-image.yml": "runs-on: [self-hosted, Linux, X64, pantheon-website]",
    "mirror-pantheon-release.yml": "runs-on: [self-hosted, Linux, X64, pantheon-website]",
    "release.yml": "runs-on: [self-hosted, Linux, X64, pantheon-website]",
}


def test_all_workflow_jobs_use_self_hosted_linux_runners():
    workflow_dir = ROOT / ".github/workflows"
    workflows = list(workflow_dir.glob("*.yml")) + list(workflow_dir.glob("*.yaml"))

    assert workflows
    assert sorted(p.name for p in workflows) == sorted(RUNNER_FOR_WORKFLOW), (
        "a new workflow has to be pinned to one of the two runners"
    )
    for workflow_path in workflows:
        workflow = workflow_path.read_text(encoding="utf-8")
        runs_on_lines = [
            line.strip() for line in workflow.splitlines()
            if line.strip().startswith("runs-on:")
        ]
        assert runs_on_lines, f"{workflow_path.name} does not define a runner"
        assert all(
            line == RUNNER_FOR_WORKFLOW[workflow_path.name]
            for line in runs_on_lines
        ), f"{workflow_path.name} is not pinned to its runner"
        # A bare three-label runs-on would match every self-hosted runner in
        # the organisation, including the live playground host.
        assert "runs-on: [self-hosted, Linux, X64]" not in workflow
        # Jobs run in a pinned container so the self-hosted runner's own
        # packages cannot drift into a build -- except where a job must run
        # outside one. Two reasons are accepted, and each must be recorded in
        # the workflow itself: the PyPI upload (its publishing action is a
        # Docker action, not dependable inside a container), and jobs that
        # drive the host docker daemon to build or create the pristine
        # environments they work in.
        containers = workflow.count("container:")
        assert containers == workflow.count("image: ubuntu:24.04")
        assert containers <= len(runs_on_lines)
        if containers < len(runs_on_lines):
            assert (
                "pypa/gh-action-pypi-publish" in workflow
                or "docker daemon" in workflow
            ), (
                f"{workflow_path.name} has a job outside a container without "
                "a reason recorded here")
        assert "ubuntu-latest" not in workflow
        assert "windows-latest" not in workflow
        assert "macos-latest" not in workflow


def test_readme_pairs_install_commands_with_native_uninstall_commands():
    readme = read("README.md")

    assert "sudo apt install ./pantheon-gpu_*_all.deb" in readme
    assert "sudo apt-get remove pantheon-gpu" in readme
    assert "sudo apt-get remove pantheongpu" in readme  # releases up to v1.0.19
    assert "sudo ./install.sh" in readme
    assert "sudo rm -f /usr/local/bin/pantheon && sudo rm -rf /opt/pantheongpu" in readme
    assert "curl -fsSL https://pantheongpu.com/uninstall.sh | sudo sh" in readme


def test_mkdocs_points_to_pantheongpu_repository():
    """The site links to the public source repository.

    This previously asserted the absence of repo_url entirely, from when the
    source was private and any link would have 404'd. The source is public now,
    so the guard is that the link points at the right repository -- not at a
    personal fork, and not at the private repository it was exported from.
    """
    mkdocs = read("mkdocs.yml")

    assert "repo_url: https://github.com/pantheongpu/pantheon\n" in mkdocs
    assert "repo_name: pantheongpu/pantheon\n" in mkdocs
    assert "saqibkh/pantheon" not in mkdocs
    assert "pantheongpu/pantheongpu\n" not in mkdocs


def test_site_declares_compact_favicon_assets():
    mkdocs = read("mkdocs.yml")
    favicon = ROOT / "docs/assets/favicon.ico"
    favicon_png = ROOT / "docs/assets/favicon.png"

    assert "favicon: assets/favicon.ico" in mkdocs
    assert favicon.exists()
    assert favicon.read_bytes()[:4] == b"\x00\x00\x01\x00"
    assert favicon.stat().st_size < 50_000
    assert favicon_png.exists()
    assert favicon_png.stat().st_size < 50_000


def test_brand_assets_are_sized_for_web_delivery():
    icon = ROOT / "docs/assets/icon.png"
    logo = ROOT / "docs/assets/logo.png"

    assert icon.stat().st_size < 100_000
    assert logo.stat().st_size < 1_000_000


def test_homepage_does_not_repeat_the_header_logo():
    index = read("docs/index.md")

    assert 'class="home-logo"' not in index
    assert 'src="assets/logo.png"' not in index


def test_benchmark_table_has_mobile_scroll_wrapper():
    benchmarks = read("docs/benchmarks.md")
    css = read("docs/css/extra.css")

    assert 'class="benchmark-table-wrap"' in benchmarks
    assert ".benchmark-table-wrap" in css
    assert "overflow-x: auto" in css


def test_benchmark_explorer_keeps_its_sidebar_without_shrinking_the_table():
    # The explorer used to hide the navigation sidebar to give the table the
    # full page width, which also hid the section's page list on the one page
    # in the section most visitors land on first. The sidebar is back, so the
    # table has to reclaim that column below the list instead -- otherwise the
    # widest table on the site loses 12.1rem for its whole scroll.
    benchmarks = read("docs/benchmarks.md")
    css = read("docs/css/extra.css")

    assert "hide:" not in benchmarks.split("# ")[0]
    assert "body:has(#benchmarkTable) .md-sidebar--primary" in css
    assert "margin-left: -12.1rem" in css


def test_filter_controls_expose_menu_state():
    benchmarks = read("docs/benchmarks.md")
    tables_js = read("docs/js/tables.js")

    assert 'aria-controls="gpuMenu"' in benchmarks
    assert 'aria-expanded="false"' in benchmarks
    assert 'aria-haspopup="true"' in benchmarks
    assert "closeBenchmarkMenus" in tables_js
    assert 'event.key === "Escape"' in tables_js


def test_benchmark_search_responds_to_all_input_changes_and_reports_result_count():
    benchmarks = read("docs/benchmarks.md")
    tables_js = read("docs/js/tables.js")

    assert 'type="search"' in benchmarks
    assert "onkeyup=" not in benchmarks
    assert 'id="benchmarkStatus"' in benchmarks
    assert 'searchInput.addEventListener("input", applyFilters)' in tables_js
    assert "${filtered.length} ${filteredLabel} shown out of ${bestRuns.length}" in tables_js


def test_benchmark_sort_headers_are_keyboard_accessible():
    tables_js = read("docs/js/tables.js")
    css = read("docs/css/extra.css")

    assert 'button.className = "benchmark-sort-button"' in tables_js
    assert 'th.setAttribute("aria-sort", sortDirectionFor(col.key))' in tables_js
    assert 'button.addEventListener("click", () => sortData(col.key))' in tables_js
    assert ".benchmark-sort-button:focus-visible" in css


def test_benchmark_version_filter_defaults_to_all_versions():
    tables_js = read("docs/js/tables.js")

    assert 'buildCheckboxMenu("versionMenu", versions, getUrlSelections("version", versions));' in tables_js
    assert "if (!rawValue) return null;" in tables_js
    assert "latestVersion" not in tables_js
    assert 'buildCheckboxMenu("versionMenu", versions, latestVersion' not in tables_js


def test_benchmark_table_sorts_versions_semantically_latest_first():
    tables_js = read("docs/js/tables.js")

    assert "let currentSort = { key: 'version', dir: 'desc' };" in tables_js
    assert "function normalizeVersion" in tables_js
    assert "function compareVersions" in tables_js
    assert 'String(value).replace(/^v/i, "")' in tables_js
    assert "part.match(/\\d+/)" in tables_js
    assert "parseInt(match[0], 10)" in tables_js
    assert "versions.sort((a, b) => compareVersions(b, a));" in tables_js
    assert 'if (currentSort.key !== "version")' in tables_js
    assert "const versionCompare = compareVersions(a.version || \"Legacy\", b.version || \"Legacy\");" in tables_js
    assert "if (versionCompare !== 0) return -versionCompare;" in tables_js


def test_unknown_version_fp64_result_is_not_published():
    web_data = read("docs/assets/web_data.json")

    assert not (ROOT / "database/pantheon_report_20260406-122531.json").exists()
    assert '"version": "vUnknown"' not in web_data
    assert '"date": "2026-04-06 12:25:34"' not in web_data
    assert '"score": 0.571593' not in web_data


def test_committed_web_data_matches_database_reports(tmp_path):
    generated_file = tmp_path / "web_data.json"

    generated_rows = generate_web_data(output_file=generated_file)
    committed_rows = json.loads(read("docs/assets/web_data.json"))

    assert generated_rows == committed_rows


def test_committed_toolkit_coverage_matches_database_reports(tmp_path):
    methodology_copy = tmp_path / "methodology.md"
    methodology_copy.write_text(read("docs/methodology.md"), encoding="utf-8")

    generate_web_data(output_file=tmp_path / "web_data.json", methodology_file=methodology_copy)

    assert methodology_copy.read_text(encoding="utf-8") == read("docs/methodology.md")


def test_toolkit_coverage_lists_only_hardware_backed_versions():
    methodology = read("docs/methodology.md")

    assert "<!-- TOOLKIT_COVERAGE:START -->" in methodology
    assert "## Toolkit and driver coverage" in methodology
    assert "| Platform | Toolkit | Driver versions | GPU models tested |" in methodology
    assert "| CUDA | 12.8 |" in methodology
    # A ROCm row must be backed by published AMD results: none while there are
    # no AMD runs (the section says so instead of showing an empty or
    # fabricated row), and once there are, a row that never counts more AMD
    # models than have results.
    web_data = json.loads(read("docs/assets/web_data.json"))
    amd_models = {row["gpu"] for row in web_data if row.get("manufacturer") == "AMD"}
    rocm_rows = [line for line in methodology.splitlines() if line.startswith("| ROCm |")]
    if amd_models:
        assert rocm_rows, "AMD results are published but the coverage table has no ROCm row"
        assert "No AMD ROCm hardware runs have been published yet" not in methodology
        for line in rocm_rows:
            counted = int(line.rstrip(" |").rsplit("|", 1)[1])
            assert 1 <= counted <= len(amd_models), line
    else:
        assert not rocm_rows
        assert "No AMD ROCm hardware runs have been published yet" in methodology


def test_database_reports_contain_no_host_identifiers():
    # This repository is public: benchmark reports must not disclose the
    # hostname or IP address of the machines that produced them. Pantheon
    # releases up to v1.0.16 still emit network_info, so run
    # website_utils/sanitize_reports.py after importing new reports.
    for report_path in sorted((ROOT / "database").rglob("*.json")):
        report = json.loads(report_path.read_text(encoding="utf-8"))

        assert "network_info" not in report, report_path.name
        flattened = json.dumps(report).lower()
        assert '"hostname"' not in flattened, report_path.name
        assert '"ip_address"' not in flattened, report_path.name


def test_report_sanitizer_is_available():
    sanitizer = read("website_utils/sanitize_reports.py")

    assert "network_info" in sanitizer
    assert "pantheon_report_*.json" in sanitizer


def test_published_atomic_results_use_maps_units():
    rows = json.loads(read("docs/assets/web_data.json"))
    atomic_units = {row["unit"] for row in rows if row.get("test") == "atomic_virus"}

    assert atomic_units == {"MAPS"}


def test_ci_checks_generated_data_drift_and_dependency_health():
    ci = read(".github/workflows/ci.yml")
    deploy = read(".github/workflows/deploy.yml")
    mirror = read(".github/workflows/mirror-pantheon-release.yml")

    assert 'python-version: ["3.11", "3.12"]' in ci
    assert "python -m pip check" in ci
    assert "python -m mkdocs build --strict" in ci
    assert "cancel-in-progress: true" in ci
    assert "python -m pip check" in deploy
    # The benchmark assets are build output, not committed. Each workflow generates them before it tests or builds, so the
    # tests read what the site would publish. The toolkit-coverage table in docs/methodology.md is generated in place and
    # stays in the repository, so it is the one file compared for drift.
    methodology_check = "cmp -s /tmp/pantheon-methodology-before.md docs/methodology.md"
    for workflow in (ci, deploy):
        assert "cp docs/methodology.md /tmp/pantheon-methodology-before.md" in workflow
        assert methodology_check in workflow
        assert "cmp -s" not in workflow.replace(methodology_check, ""), "only methodology.md is compared"
        generate = workflow.index("python website_utils/generate_web_data.py")
        tests = workflow.index("python -m pytest")
        build = workflow.index("python -m mkdocs build --strict")
        assert generate < tests < build
    verify = mirror.split("- name: Verify website", 1)[1].split("- name: Deploy website", 1)[0]
    steps = [verify.index(step) for step in (
        "python website_utils/generate_web_data.py", "python -m pytest",
        "git diff --exit-code -- docs/methodology.md", "python -m mkdocs build --strict")]
    assert steps == sorted(steps)
    assert "docs/assets" not in verify
    assert 'git config --global --add safe.directory "$GITHUB_WORKSPACE"' in deploy
    assert "python -m pip check" in mirror
    assert 'git config --global --add safe.directory "$GITHUB_WORKSPACE"' in mirror


GENERATED_ASSETS = ("docs/assets/web_data.json", "docs/assets/gpu_history.json", "docs/assets/unsupported_workloads.json",
                    "docs/assets/fault_ledger.json")


def test_the_generated_benchmark_assets_are_ignored_and_not_tracked():
    ignore = read(".gitignore").splitlines()
    for asset in GENERATED_ASSETS:
        assert "/" + asset in ignore, asset
    if shutil.which("git") is None or not (ROOT / ".git").exists():
        pytest.skip("needs a git checkout")
    # The CI job container runs as root over a checkout another user owns, which git refuses to read unless told.
    tracked = subprocess.run(["git", "-c", "safe.directory=*", "ls-files", "--", *GENERATED_ASSETS], cwd=ROOT,
                             capture_output=True, text=True, timeout=60)
    assert tracked.returncode == 0, tracked.stderr
    assert tracked.stdout.split() == [], "a generated file is tracked again: " + tracked.stdout


def test_the_documentation_says_the_generated_assets_are_not_committed():
    for name in ("CLAUDE.md", "README.md", ".cursorrules"):
        text = read(name)
        assert "git-ignored" in text, name
        assert "commit docs/assets/web_data.json" not in text, name
        assert "commit it alongside the reports" not in text, name


def test_pytest_makes_sure_the_generated_assets_exist_before_any_test_reads_them():
    assert "ensure_generated_data()" in read("conftest.py")
    for asset in GENERATED_ASSETS:
        assert (ROOT / asset).is_file(), asset         # which conftest.py has just made sure of


def test_ensure_generated_data_regenerates_only_what_is_missing_or_stale(tmp_path):
    from website_utils.ensure_generated_data import ensure_generated_data, stale_outputs

    (tmp_path / "database").mkdir()
    (tmp_path / "website_utils").mkdir()
    report = tmp_path / "database" / "pantheon_report_1.json"
    source = tmp_path / "website_utils" / "generate_web_data.py"
    report.write_text("{}")
    source.write_text("")
    outputs = (tmp_path / "web_data.json", tmp_path / "gpu_history.json")
    runs = []

    def generate():
        runs.append(1)
        for path in outputs:
            path.write_text("[]")
            os.utime(path, (2_000, 2_000))

    for path in (report, source):
        os.utime(path, (1_000, 1_000))

    assert stale_outputs(tmp_path, outputs) == list(outputs)               # nothing generated yet
    assert ensure_generated_data(tmp_path, outputs, generate) is True and len(runs) == 1
    assert ensure_generated_data(tmp_path, outputs, generate) is False and len(runs) == 1   # current: left alone

    os.utime(report, (3_000, 3_000))                                      # a newer report makes both stale
    assert stale_outputs(tmp_path, outputs) == list(outputs)
    assert ensure_generated_data(tmp_path, outputs, generate) is True and len(runs) == 2

    os.utime(source, (4_000, 4_000))                                      # so does a newer generator
    assert ensure_generated_data(tmp_path, outputs, generate) is True and len(runs) == 3

    for path in outputs:                                                   # bring both up to date again
        os.utime(path, (5_000, 5_000))
    assert stale_outputs(tmp_path, outputs) == []
    outputs[0].unlink()                                                    # a missing file is stale on its own
    assert stale_outputs(tmp_path, outputs) == [outputs[0]]


def test_every_workflow_that_runs_pytest_installs_node_for_the_explorer_tests():
    # The explorer tests need node and fail, rather than skip, when CI is set. A job container without it fails the
    # whole workflow at the test step, and for Publish Website that means the site is not deployed.
    workflows = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
    running_pytest = [path for path in workflows if "pytest" in path.read_text(encoding="utf-8")]
    assert {path.name for path in running_pytest} >= {"ci.yml", "deploy.yml", "mirror-pantheon-release.yml"}
    for path in running_pytest:
        assert "nodejs" in path.read_text(encoding="utf-8"), path.name + " runs pytest without installing nodejs"


def test_mirror_release_workflow_accepts_manual_and_dispatch_events_and_validates_assets():
    workflow = read(".github/workflows/mirror-pantheon-release.yml")

    assert "workflow_dispatch:" in workflow
    assert "repository_dispatch:" in workflow
    assert "types: [pantheongpu_released]" in workflow
    assert "actions/checkout@v4" in workflow
    assert "ref: ${{ github.ref_name }}" in workflow
    assert "Resolve workflow options" in workflow
    assert "github.event.client_payload.tag" in workflow
    assert "github.event.inputs.tag" in workflow
    assert "pantheongpu/pantheongpu" in workflow
    assert "repos/pantheongpu/pantheongpu/releases/latest" in workflow
    assert "repos/pantheongpu/pantheongpu/releases/tags/" in workflow
    assert "repos/pantheongpu/pantheongpu/releases/assets/" in workflow
    assert "gh release download" not in workflow
    assert "PANTHEON_SOURCE_REPO_TOKEN" in workflow
    assert "GH_REPO: ${{ github.repository }}" in workflow
    assert "Check source repository token access" in workflow
    assert "Scope: repo" in workflow
    assert ".deb$" in workflow
    assert "Source release is missing a .deb asset." in workflow
    assert "Source release is missing a .tar.gz asset." in workflow
    assert "Source release is missing a .zip asset." in workflow
    assert 'dpkg-deb --info "${package}"' in workflow
    assert 'tar -tzf "${archive}"' in workflow
    assert 'zip -T "${archive}"' in workflow
    assert "Reject source repository files in release bundles" in workflow
    assert 'blocked_exact = {"pantheon.py", "tuning.py", "monitor.py"}' in workflow
    assert 'blocked_dirs = {".git", "kernels", "tests", "website_utils"}' in workflow
    assert "Release bundles include files from the private source repository:" in workflow
    assert "overwrite" in workflow
    assert "Check mirrored release status" in workflow
    assert "exists=true" in workflow
    assert "steps.options.outputs.overwrite == 'true'" in workflow
    assert "steps.mirrored.outputs.exists != 'true'" in workflow
    assert "gh release create" in workflow
    assert "Fetch website release list" in workflow
    assert 'repos/${GITHUB_REPOSITORY}/releases' in workflow
    assert "website-releases.json" in workflow
    assert "source-releases.json" not in workflow
    assert "website_utils/update_release_page.py" in workflow
    assert "--releases-json website-releases.json" in workflow
    # The release page is proposed as a pull request now, so the staging and
    # the push live in the shared action rather than here.
    assert "./.github/actions/propose-to-main" in workflow
    assert "paths: docs/release.md" in workflow
    assert "git push" not in workflow
    assert "cache: pip" not in workflow
    assert "mkdocs gh-deploy --force" in workflow


def test_release_page_generator_is_available():
    script = read("website_utils/update_release_page.py")

    assert "def build_page" in script
    assert "docs/release.md" not in script
    assert "def build_release_section" in script
    assert "def asset_sort_value" in script
    assert "def build_version_nav" not in script
    assert "def release_anchor" not in script
    assert "releases-json" in script
    assert 'name.endswith(".deb")' in script


def test_release_page_generator_writes_all_releases_latest_first(tmp_path):
    module_path = ROOT / "website_utils/update_release_page.py"
    spec = importlib.util.spec_from_file_location("update_release_page", module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assets_dir = tmp_path / "assets"
    assets_dir.mkdir()
    (assets_dir / "pantheongpu_1.0.8_amd64.deb").write_bytes(b"deb")
    (assets_dir / "pantheon-1.0.8.tar.gz").write_bytes(b"tar")
    (assets_dir / "pantheon-1.0.8.zip").write_bytes(b"zip")
    release = {
        "tag_name": "v1.0.8",
        "name": "Pantheon v1.0.8",
        "published_at": "2026-05-21T05:00:02Z",
        "body": "## What's Changed\n* Fixed releases",
        "assets": [
            {"name": "pantheongpu_1.0.8_amd64.deb", "size": 12345},
            {"name": "pantheon-1.0.8.tar.gz", "size": 999},
            {"name": "pantheon-1.0.8.zip", "size": 999},
        ],
    }
    older_release = {
        "tag_name": "v1.0.7",
        "name": "Pantheon v1.0.7",
        "published_at": "2026-04-06T05:00:02Z",
        "body": "Previous release",
        "assets": [
            {"name": "pantheon-1.0.7.tar.gz", "size": 2048},
            {"name": "pantheon-1.0.7.zip", "size": 4096},
        ],
    }

    page = module.build_page(
        release,
        assets_dir,
        "pantheongpu/pantheongpu_website",
        [older_release, release],
    )

    assert "## Pantheon v1.0.8 (Latest)" in page
    assert "## Pantheon v1.0.7 (Latest)" not in page
    assert "## Pantheon v1.0.7" in page
    assert 'class="release-version-nav"' not in page
    assert '<section id=' not in page
    assert page.index("## Pantheon v1.0.8 (Latest)") < page.index("## Pantheon v1.0.7")
    assert "**Release Date:** May 21, 2026" in page
    assert "#### What's Changed" in page
    assert "Pantheon v1.0.8 Debian Package" in page
    assert "pantheongpu_1.0.8_amd64.deb" in page
    assert "12.1 KB" in page
    assert "pantheon-1.0.8.tar.gz" in page
    assert "pantheon-1.0.8.zip" in page
    assert "Tarball" in page
    assert "ZIP Bundle" in page
    assert page.index("pantheongpu_1.0.8_amd64.deb") < page.index("pantheon-1.0.8.tar.gz")
    assert "pantheon-1.0.7.tar.gz" in page
    assert "pantheon-1.0.7.zip" in page
    assert "2.0 KB" in page
    assert "4.0 KB" in page


def test_wide_layout_is_scoped_to_benchmark_page():
    css = read("docs/css/extra.css")

    assert "body:has(#benchmarkTable) .md-grid" in css
    assert "\n.md-grid {\n  max-width: 95vw" not in css


def test_desktop_pages_share_one_layout_width():
    """The side menu and text must not move from one page to the next on a desktop screen."""
    extra = read("docs/css/extra.css")

    assert ".md-grid { max-width: min(92rem, 95vw); }" in read("docs/css/modern.css")
    for selector in ("body:has(#benchmarkTable) .md-grid", "body:has(#chart-memory-read):not"):
        for found in re.finditer(re.escape(selector), extra):
            before = extra[:found.start()]
            # The nearest media query above a per-page width keeps it off desktop screens.
            media = before[before.rindex("@media"):].split("{")[0]
            assert "max-width" in media, media


def test_report_pages_have_figures_and_wider_layout():
    css = read("docs/css/extra.css")

    assert "body:has(.report-byline) .md-grid" in css
    assert "max-width: min(1760px, 98vw)" in css
    assert "body:has(.report-byline) .md-main__inner" in css
    assert "column-gap: 2.4rem" in css
    assert "body:has(.report-byline) .md-content__inner" in css
    assert "max-width: 900px" in css
    assert ".report-figure" in css
    assert ".report-chart-svg" in css
    assert ".report-chart-title" in css
    assert "reportChartGradient" not in css


def test_release_page_uses_version_navigation_without_a_second_content_column():
    release = read("docs/release.md")
    css = read("docs/css/modern.css")
    release_nav = read("docs/js/release-nav.js")

    latest = re.search(r"^## Pantheon (v[\d.]+) \(Latest\)$", release, re.MULTILINE)

    assert latest is not None
    latest_tag = latest.group(1)
    latest_version = latest_tag.removeprefix("v")
    assert release.count("(Latest)") == 1
    # Assert the latest release offers downloads, not that it offers one
    # particular packaging format: 1.1.0 replaced the Debian package with a
    # wheel, and pinning the old shape here only dated the test.
    latest_section = release.split(f"## Pantheon {latest_tag}", 1)[1].split("\n---", 1)[0]
    assert f"releases/download/{latest_tag}/" in latest_section
    assert f"Pantheon {latest_tag} Checksums" in latest_section
    assert latest_version in latest_section
    assert "## Pantheon v1.0.8" in release
    assert "## Pantheon v1.0.8 (Latest)" not in release
    assert "v1.0.9" not in release
    assert "## Pantheon v1.0.7" in release
    assert "Download stable releases" in release
    assert "TarFile" not in release
    assert "ZipFile" not in release
    assert 'class="release-version-nav"' not in release
    assert ".release-page" not in css
    assert ".md-sidebar--primary .release-version-nav" in css
    # The nav is generated from the page's release headings. It previously
    # hardcoded a version list, and these assertions pinned that stale list in
    # place, which is why the drift went unnoticed for several releases.
    assert "release-version-nav" in release_nav
    assert ".md-typeset h2[id]" in release_nav


def test_readme_documents_release_mirroring_secret():
    readme = read("README.md")

    assert "Mirror Pantheon Releases" in readme
    assert "PANTHEON_SOURCE_REPO_TOKEN" in readme
    assert "PANTHEON_WEBSITE_RELEASE_TOKEN" in readme
    assert "Installing Pantheon and Downloading Releases" in readme
    assert "pantheon --test baseline_metrics --duration 10" in readme
    assert "tag like `v1.0.19`" in readme
    assert "tag like `v1.0.8`" not in readme
    assert "`*.deb`" in readme
    assert "repository dispatch" in readme
    assert "source-tree paths" in readme
    assert "public website repo" in readme
    assert "pantheongpu/pantheongpu" in readme
    assert "overwrite" in readme


def test_no_known_mojibake_in_user_facing_sources():
    paths = [
        "README.md",
        "docs/benchmarks.md",
        "docs/release.md",
        "docs/reports.md",
        "docs/reports/silicon-segregation.md",
        "docs/reports/tensor-lineage.md",
        "docs/js/tables.js",
        "docs/js/charts.js",
    ]

    for path in paths:
        text = read(path)
        assert "Â" not in text, path
        assert "ðŸ" not in text, path


def test_no_report_filename_carries_a_host_identifier():
    """This repository is public. A host IP in a filename is as much a leak as
    one in the file body, and the body scrub never looked at names."""
    import re
    db = Path(__file__).resolve().parent.parent / "database"
    ip = re.compile(r"(?<!\d)\d{1,3}([._]\d{1,3}){3}(?!\d)")
    def leaks(name):
        m = ip.search(name)
        if m and all(0 <= int(p) <= 255 for p in re.split(r"[._]", m.group(0))):
            return True
        return "InternalHost" in name
    offenders = sorted(p.name for p in db.rglob("*.json") if leaks(p.name))
    assert offenders == [], (
        "Report filenames still carry a host identifier. Run:\n"
        "    python3 website_utils/sanitize_reports.py\n"
        f"and commit the result. First offenders: {offenders[:5]}")


def test_host_free_name_preserves_model_and_timestamp():
    import importlib.util
    root = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location(
        "sr", root / "website_utils" / "sanitize_reports.py")
    sr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sr)

    assert sr.host_free_name(
        "a100_129.153.20.126_pantheon_report_20260826-164123_0001_memory_read_gpu0.json"
    ) == "a100_pantheon_report_20260826-164123_0001_memory_read_gpu0.json"
    assert sr.host_free_name(
        "a100_129_153_20_126_cache_lat_191356_gpu0.json"
    ) == "a100_cache_lat_191356_gpu0.json"
    # An already-clean name must be left exactly alone.
    clean = "a100_pantheon_report_20260826-164123_0001_memory_read_gpu0.json"
    assert sr.host_free_name(clean) == clean


def test_published_uuids_match_the_reports():
    """The id shown on the site must be findable in database/.

    GPU UUIDs are published verbatim by the owner's decision (2026-08-31):
    they identify a card, not a host, and hashing them left the site showing
    ids that matched nothing in the reports. Every published uuid must appear
    exactly as some report's uuid. Reports imported while the pipeline hashed
    ids only have the pseudonym left, so those match on the pseudonym itself.
    """
    root = Path(__file__).resolve().parent.parent
    data = json.loads((root / "docs" / "assets" / "web_data.json").read_text())

    report_uuids = set()
    for path in (root / "database").rglob("*.json"):
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for gpu in report.get("gpu_static_info") or []:
            if isinstance(gpu, dict) and gpu.get("uuid"):
                report_uuids.add(str(gpu["uuid"]).strip())

    orphans = sorted({
        row["uuid"] for row in data
        if isinstance(row.get("uuid"), str)
        and row["uuid"] != "Unknown"
        and row["uuid"] not in report_uuids
    })
    assert orphans == [], f"published uuids not found in any report: {orphans[:3]}"


def test_sanitizer_preserves_gpu_identity(tmp_path):
    """Only host identifiers are scrubbed; GPU uuid and serial pass verbatim.

    The uuid keys per-card identity and history across the dashboards, and the
    owner decided (2026-08-31) that uuid and serial are published as recorded.
    A sanitizer change that hashes, redacts or renames either would silently
    split a card's history on the next import, so pin the contract here.
    """
    import importlib.util
    root = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location(
        "sr", root / "website_utils" / "sanitize_reports.py")
    sr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sr)

    report = tmp_path / "pantheon_report_20260831-000000.json"
    report.write_text(json.dumps({
        "pantheon_version": "1.1.0",
        "network_info": {"hostname": "bench-host", "ip_address": "10.0.0.5"},
        "gpu_static_info": [{
            "name": "Example GPU",
            "uuid": "GPU-58e902aa-1111-2222-3333-444444444444",
            "serial": "1650123456789",
        }],
        "test_results": [],
    }, indent=4) + "\n")

    assert sr.sanitize_report(report) is True
    data = json.loads(report.read_text())
    assert "network_info" not in data, "host identifiers must still be scrubbed"
    gpu = data["gpu_static_info"][0]
    assert gpu["uuid"] == "GPU-58e902aa-1111-2222-3333-444444444444"
    assert gpu["serial"] == "1650123456789"


def _load_sanitizer():
    import importlib.util
    root = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location(
        "sr", root / "website_utils" / "sanitize_reports.py")
    sr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sr)
    return sr


def test_sanitizer_rewrites_personal_home_paths_only(tmp_path):
    """Command lines carry the benchmark user's home directory.

    Every /home/<name> becomes /home/user, in any string field, except the
    generic homes. The rewrite is on the file text, so the formatting and key
    order of the report survive and the diff is only the replaced paths."""
    sr = _load_sanitizer()
    report = tmp_path / "pantheon_report_20261010-000000.json"
    original = (
        '{\n'
        '  "pantheon_version": "1.2.2",\n'
        '  "note": "built in /home/alice/pantheon",\n'
        '  "gpu_static_info": [{"uuid": "GPU-58e902aa-1111", "serial": "1650123456789"}],\n'
        '  "test_results": [\n'
        '    {"Test Name": "memory_read", "Command Lines":'
        ' "/home/saqib/.cache/x/memory_read 0 300; /home/maheen/y; /home/ubuntu/z;'
        ' /home/user/w; /home/root-ish/q; /root/ok"}\n'
        '  ]\n'
        '}\n')
    report.write_text(original)

    assert sr.sanitize_report(report) is True
    text = report.read_text()
    assert text == (original
                    .replace("/home/alice", "/home/user")
                    .replace("/home/saqib", "/home/user")
                    .replace("/home/maheen", "/home/user")
                    .replace("/home/root-ish", "/home/user"))
    assert "/home/ubuntu/z" in text and "/root/ok" in text
    assert "GPU-58e902aa-1111" in text and "1650123456789" in text
    # A second pass has nothing left to do.
    assert sr.sanitize_report(report) is False


def test_sanitizer_scrubs_home_paths_together_with_network_info(tmp_path):
    sr = _load_sanitizer()
    report = tmp_path / "pantheon_report_20261010-000001.json"
    report.write_text(json.dumps({
        "network_info": {"hostname": "bench-host"},
        "test_results": [{"Command Lines": "/home/saqib/run"}],
    }, indent=4) + "\n")

    assert sr.sanitize_report(report) is True
    data = json.loads(report.read_text())
    assert "network_info" not in data
    assert data["test_results"][0]["Command Lines"] == "/home/user/run"


def test_sanitizer_scrubs_hostname_from_rocprof_trace_paths(tmp_path):
    sr = _load_sanitizer()
    base = "results/1/profiles/memory_read/gpu1/"
    report = tmp_path / "pantheon_report_20261010-000002.json"
    report.write_text(json.dumps({"test_results": [{"Profiler Trace Files": "|".join([
        base + "rocprof/bench-host/42_kernel_trace.csv",
        base + "rocprof/bench-host/42_hip_api_trace.csv",
        base + "trace.nsys-rep",
    ])}]}, indent=4) + "\n")

    assert sr.sanitize_report(report) is True
    text = report.read_text()
    assert "bench-host" not in text
    assert base + "rocprof/host/42_kernel_trace.csv|" in text
    assert base + "trace.nsys-rep" in text
    # A second pass has nothing left to do.
    assert sr.sanitize_report(report) is False


def test_published_reports_carry_no_hostname_in_trace_paths():
    """Fix with: python3 website_utils/sanitize_reports.py"""
    root = Path(__file__).resolve().parent.parent
    sr = _load_sanitizer()
    offenders = []
    for path in sorted((root / "database").rglob("*.json")):
        text = path.read_text(encoding="utf-8", errors="replace")
        if "/rocprof/" in text and sr.scrub_trace_hosts(text) != text:
            offenders.append(path.name)
    assert offenders == [], offenders[:5]


def test_published_reports_carry_no_personal_home_paths():
    """338 reports once named the benchmark users in their command lines.

    Fix with: python3 website_utils/sanitize_reports.py"""
    root = Path(__file__).resolve().parent.parent
    sr = _load_sanitizer()
    offenders = []
    for path in sorted((root / "database").rglob("*.json")):
        text = path.read_text(encoding="utf-8", errors="replace")
        if "/home/" in text and sr.scrub_home_paths(text) != text:
            offenders.append(path.name)
    assert offenders == [], (
        "reports still carry a personal home directory; run "
        f"python3 website_utils/sanitize_reports.py. First: {offenders[:5]}")
    for name in ("saqib", "maheen"):
        assert not any(
            f"/home/{name}" in p.read_text(encoding="utf-8", errors="replace")
            for p in (root / "database").rglob("*.json")), name


def test_failed_workloads_are_not_described_as_unmeasured_paths():
    unsupported = json.loads(read("docs/assets/unsupported_workloads.json"))
    failed = [e for e in unsupported if e["status"] == "FAILED"]
    assert failed
    assert not any("did not run on this host" in e["reason"] for e in failed)
    assert all(e["status"] in {"UNSUPPORTED", "NO_MEASUREMENT", "FAILED"} for e in unsupported)
    keys = [json.dumps({k: v for k, v in e.items() if k != "source_report"}, sort_keys=True)
            for e in unsupported]
    assert len(keys) == len(set(keys)), "unsupported_workloads.json repeats an entry"
    page = read("docs/benchmarks.md")
    for status in ("UNSUPPORTED", "NO_MEASUREMENT", "FAILED"):
        assert f"`{status}`" in page, status
    assert not any(row["unit"] == "ERR" for row in _published_rows())


def test_published_data_has_no_placeholder_driver_or_zero_memory():
    rows = _published_rows()
    assert not [r for r in rows if r["driver"] == "ROCm Driver"]
    assert not [r for r in rows if r["memory_total"] == 0]
    assert "ROCm Driver" not in read("docs/methodology.md")


def test_best_run_grouping_does_not_cross_versions_or_units():
    """The best-run view must not compare numbers that are not comparable.

    Grouping only by GPU and workload let a workload whose metric changed
    between releases show whichever version produced the larger figure, and let
    a run recorded in Watts out-rank the same workload's TFLOPS runs purely
    because the number was bigger. On the published dataset that affected 151
    of 580 groups, 33 of which were being won by a wattage reading.

    generate_web_data.py already keys on version for the same reason; this
    keeps the client side consistent with it.
    """
    tables = read("docs/js/tables.js")
    grouping = re.search(r"function getBestRunsOnly\(data\)\s*\{(.*?)\n\}", tables, re.S)
    assert grouping, "getBestRunsOnly should exist"
    body = grouping.group(1)
    key_line = re.search(r"const key = `([^`]+)`", body)
    assert key_line, "the grouping key should be a template literal"
    key = key_line.group(1)
    for field in ("row.gpu", "row.test", "row.version", "row.unit"):
        assert field in key, f"the best-run key must include {field}: {key}"


def test_brand_marks_have_no_white_frame():
    """The header logo shipped inside an opaque white frame.

    icon.png was a 77px mark centred in a 128px canvas, the surrounding 26px
    filled with opaque white, and favicon.png padded the same way. The site
    header is the page surface, so on the dark scheme that frame rendered as a
    white box around the logo.
    """
    from PIL import Image

    for name in ("icon.png", "favicon.png"):
        image = Image.open(ROOT / "docs" / "assets" / name).convert("RGBA")
        width, height = image.size
        pixels = image.load()

        border = [pixels[x, y]
                  for x in range(width) for y in (0, height - 1)]
        border += [pixels[x, y]
                   for y in range(height) for x in (0, width - 1)]

        framed = [p for p in border if p[3] > 200 and min(p[:3]) > 235]
        assert not framed, (
            f"{name} has {len(framed)} opaque near-white border pixels; the "
            "mark should reach the edge of its canvas")


def test_social_image_has_no_empty_band():
    """logo.png carried 131px of fully transparent rows below the artwork.

    Social platforms flatten transparency, so that dead space rendered as a
    bar across the bottom of every link preview.
    """
    from PIL import Image

    image = Image.open(ROOT / "docs" / "assets" / "logo.png").convert("RGBA")
    assert image.getbbox() == (0, 0, *image.size), (
        "logo.png has fully transparent rows or columns at its edges")
def test_release_page_lists_the_wheel():
    """The wheel is the install path a 1.1.0 reader needs.

    The generator filtered assets through an allowlist of .deb/.tar.gz/.zip,
    so the wheel was dropped from the download table without any error --
    the release page simply did not offer the artifact the release exists to
    deliver.
    """
    release_page = read("docs/release.md")
    assert "pantheon_gpu-1.1.0-py3-none-any.whl" in release_page
    assert "`.whl`" in release_page
    # Two different .tar.gz files ship in the same release; identical labels
    # would leave a reader choosing between two rows claiming to be the same.
    assert "Pantheon v1.1.0 Source Tarball" in release_page
    assert "Pantheon v1.1.0 Source Distribution" in release_page
    assert release_page.count("Pantheon v1.1.0 Tarball") == 0


def test_release_workflow_updates_and_deploys_the_release_page():
    """Publishing a release has to leave docs/release.md describing it.

    The Release workflow published 1.1.0 without touching the page, so the
    newest release sat on the releases tab while the site kept describing the
    previous one. The page was only correct because it was regenerated by
    hand afterwards.
    """
    workflow = read(".github/workflows/release.yml")

    assert "website_utils/update_release_page.py" in workflow, (
        "publishing must regenerate the release page")
    # The page is proposed as a pull request rather than pushed, so that main
    # can be protected; the push itself now lives in the shared action.
    assert "./.github/actions/propose-to-main" in workflow

    # A push authenticated with GITHUB_TOKEN does not start another workflow,
    # so without an explicit dispatch the regenerated page never deploys.
    assert "actions/workflows/deploy.yml/dispatches" in workflow
    assert "actions: write" in workflow

    # The dry run renders the page too. The generator once dropped the wheel
    # from the download table silently, which a build-only dry run would miss.
    assert "dry-run-release.md" in workflow
    assert "the release page would not list" in workflow


def _published_rows():
    return json.loads(read("docs/assets/web_data.json"))


def test_published_data_never_reports_an_absent_sensor_as_zero():
    """A sensor that was never read is not a reading of zero.

    Pantheon recorded absent sensors as 0 until v1.1.0, and the generator
    defaulted the same fields to 0 when the key was missing. The published
    dataset therefore asserted measurements nobody took: 0 mV core voltage on
    every one of 1317 rows, and 0 C memory temperature on 1234 of them.
    """
    from website_utils.generate_web_data import ABSENT_WHEN_ZERO

    offenders = {}
    for row in _published_rows():
        for field in ABSENT_WHEN_ZERO:
            value = row.get(field)
            if str(value) in ("0", "0.0"):
                offenders.setdefault(field, 0)
                offenders[field] += 1

    assert not offenders, f"absent sensors published as zero: {offenders}"


def test_published_data_keeps_measured_zeros():
    """The opposite failure: discarding a real result because it is zero.

    A throttle time of 0s means the GPU never throttled, which is the good
    outcome and the common one. It must stay a number.
    """
    rows = _published_rows()
    measured_zero = [r for r in rows if str(r.get("throttle_time")) in ("0", "0.0")]

    assert measured_zero, "expected runs that never throttled"
    assert not any(r.get("throttle_time") == "N/A" for r in rows), (
        "throttle_time must not be reported as unknown")

    tables = read("docs/js/tables.js")
    assert 'value === 0 || value === "0"' not in tables, (
        "formatMetric must not treat every zero as a missing value")


def test_published_data_carries_no_retired_metric_units():
    """Ten AI workloads shared one kernel before v1.0.19.

    Six compiled to byte-identical SASS, yet each published its own invented
    unit as though it measured something distinct. The throughput numbers are
    real; the metric names describe work that never happened.
    """
    from website_utils.generate_web_data import is_retired_metric

    rows = _published_rows()
    leaked = sorted({
        (row.get("test"), row.get("version"), row.get("unit"))
        for row in rows if is_retired_metric(row.get("unit"), row.get("version"))
    })
    assert not leaked, f"retired metric units on the leaderboard: {leaked}"

    published = {row.get("unit") for row in rows}
    # scheduler and atomic_virus were never part of that change.
    assert "KIPS" in published and "MAPS" in published
    # The rewritten AI workloads report these units for real from v1.1.0 on;
    # a filter that keys on the unit alone erases them from the site.
    assert {"prompt-tokens/s", "tokens/s", "cache-updates/s", "graph-steps/s"} <= published
def test_no_workflow_pushes_straight_to_main():
    """Automation must go through a pull request, like a person does.

    main cannot be protected while workflows push to it: a ruleset rejects
    them, and on a free organisation GitHub Actions cannot be granted a
    bypass on a repository ruleset. Routing automation through pull requests
    is what makes protecting the branch possible at all.
    """
    import glob

    # Pushing to a pull request's own branch is fine -- that is how the
    # sanitizer scrubs a sweep in place. Only main is off limits.
    offenders = [
        Path(path).name
        for path in sorted(glob.glob(str(ROOT / ".github" / "workflows" / "*.yml")))
        if "HEAD:main" in Path(path).read_text(encoding="utf-8")
        or "push origin main" in Path(path).read_text(encoding="utf-8")
    ]

    assert not offenders, (
        f"these workflows push to main directly instead of using the "
        f"propose-to-main action: {offenders}")


def test_writers_to_main_use_the_pull_request_action():
    action = read(".github/actions/propose-to-main/action.yml")

    # The fallback exists so this can merge before the token is created, but
    # it has to announce itself rather than look healthy.
    assert "::warning::No bot token configured" in action

    for name in ("sanitize-imports", "release", "mirror-pantheon-release"):
        workflow = read(f".github/workflows/{name}.yml")
        assert "./.github/actions/propose-to-main" in workflow, (
            f"{name}.yml still writes to main on its own")
        assert "PANTHEON_BOT_TOKEN" in workflow

    # release and mirror build in a workspace holding the Pantheon checkout,
    # build venvs and downloaded assets, so they stage one file rather than
    # everything -- otherwise the whole build would be committed.
    for name in ("release", "mirror-pantheon-release"):
        assert "paths: docs/release.md" in read(f".github/workflows/{name}.yml")


def test_gpu_identity_is_defined_once_and_does_not_rehash():
    """The published GPU id must match the id in the reports.

    The sanitizer and the generator each carried their own copy of the
    identity function once, and the copies drifted: every id was hashed twice
    on its way to the leaderboard, so a card with 152 reports could not be
    found under the id those reports carry. The identity is now the UUID
    verbatim (owner decision, 2026-08-31), and it must stay defined once in
    website_utils.gpu_identity so it cannot drift again.
    """
    from website_utils.gpu_identity import public_gpu_id
    from website_utils.generate_web_data import public_gpu_id as generator_id
    from website_utils.sanitize_reports import public_gpu_id as sanitizer_id

    raw = "GPU-9da9ed85-1507-6d1d-da6f-f630d9ab14dc"

    assert public_gpu_id(raw) == raw, "the published id is the uuid, verbatim"
    assert generator_id(raw) == sanitizer_id(raw) == raw
    # Applying it twice must be a no-op, or a card splits in two on re-import.
    assert public_gpu_id(public_gpu_id(raw)) == raw
    # Legacy pseudonyms from the era the pipeline hashed ids pass unchanged.
    legacy = "GPU-3b7b76365f4d"
    assert public_gpu_id(legacy) == legacy

    # Neither module may grow its own identity hashing again. The salt was the
    # marker of a private hashing copy: sanitize_reports also hashes file
    # contents for filenames, which is unrelated.
    for module in ("generate_web_data", "sanitize_reports"):
        source = read(f"website_utils/{module}.py")
        assert "PUBLIC_ID_SALT" not in source, (
            f"{module} must use website_utils.gpu_identity, not hash its own")


def test_published_ids_match_the_reports():
    published = {row["uuid"] for row in _published_rows()}

    stored = set()
    for path in (ROOT / "database").glob("pantheon_report_*.json"):
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        info = report.get("gpu_static_info")
        if isinstance(info, list):
            info = info[0] if info else {}
        identifier = str((info or {}).get("uuid", "")).strip()
        if identifier.startswith("GPU-") and len(identifier) == 16:
            stored.add(identifier)

    assert stored, "expected pseudonymised ids in the reports"

    # A card is legitimately absent when every one of its runs was excluded --
    # an incomplete run, a multi-GPU workload that did not run, or a retired metric. Anything
    # else means the id does not join, which is the bug this guards.
    from website_utils.generate_web_data import (
        MULTI_GPU_TESTS, is_retired_metric, is_unmeasured, to_float)

    publishable = set()
    for path in (ROOT / "database").glob("*pantheon_report_*.json"):
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if report.get("run_status") not in (None, "complete"):
            continue
        info = report.get("gpu_static_info")
        if isinstance(info, list):
            info = info[0] if info else {}
        identifier = str((info or {}).get("uuid", "")).strip()
        results = report.get("test_results", [])
        if isinstance(results, dict):
            results = list(results.values())
        for result in results:
            if not isinstance(result, dict):
                continue
            name = str(result.get("Test Name", "")).lower()
            version = result.get("Version") or report.get("Version") or report.get("pantheon_version")
            unit = str(result.get("Unit"))
            if name and not (name in MULTI_GPU_TESTS and not to_float(result.get("Score")) > 0) \
                    and not is_retired_metric(unit, version) \
                    and not is_unmeasured(name, to_float(result.get("Score"), default=None), unit):
                publishable.add(identifier)

    unexplained = (stored & publishable) - published
    assert not unexplained, (
        f"cards with publishable runs missing from the site: {sorted(unexplained)}")


def test_per_card_history_keeps_every_run():
    """The leaderboard drops the runs a degradation view needs.

    It keeps the best run per card, workload and release, so a card that
    slows down is invisible there: the good early run wins and later, worse
    runs are discarded.
    """
    history = json.loads(read("docs/assets/gpu_history.json"))
    leaderboard = _published_rows()

    assert history, "expected a per-card history dataset"
    assert not any("_kind" in run for run in history), (
        "provenance is internal to the generator and must not be published")

    series = {}
    for run in history:
        series.setdefault((run["card"], run["test"]), []).append(run)
    repeated = [runs for runs in series.values() if len(runs) > 1]
    assert repeated, "history must retain more than one run per card and workload"

    # Cards without a UUID must not collapse into a single shared series, or
    # the chart shows unrelated hardware as one card swinging wildly.
    assert "Unknown" not in {run["card"] for run in history}

    published_tests = {row["test"] for row in leaderboard}
    assert {run["test"] for run in history} <= published_tests, (
        "history must not surface workloads the leaderboard excludes")


def test_history_collapses_the_files_one_run_writes():
    """A single run writes a per-test record and a summary repeating it."""
    from website_utils.generate_web_data import dedupe_history

    shared = {"card": "GPU-abc123abc123", "test": "memory_read",
              "version": "1.1.0", "unit": "GB/s", "score": 327.29}
    runs = [
        dict(shared, date="2026-08-30 17:02:24", _kind="completed_workload"),
        dict(shared, date="2026-08-30 17:07:55", _kind=None),
    ]
    kept = dedupe_history(runs)
    assert len(kept) == 1
    assert kept[0]["date"] == "2026-08-30 17:02:24", (
        "the per-test record is when the run happened; the summary repeats it")

    # Two runs that merely score alike are different measurements.
    distinct = dedupe_history([
        dict(shared, date="2026-08-01 10:00:00", _kind="completed_workload"),
        dict(shared, date="2026-08-20 10:00:00", _kind="completed_workload"),
    ])
    assert len(distinct) == 2


def test_history_page_is_reachable_and_wired():
    mkdocs = read("mkdocs.yml")
    assert "js/gpu-history.js" in mkdocs
    assert "gpu-history.md" in mkdocs, "the page must be in the nav"

    page = read("docs/gpu-history.md")
    for element in ("gpuHistoryChart", "gpuHistoryCard", "gpuHistoryTest"):
        assert element in page
        assert element in read("docs/js/gpu-history.js")


def test_sanitizer_also_runs_on_pull_requests():
    """A sweep arriving on a branch was bypassing the sanitizer entirely.

    It only fired on pushes to main, so 55 filenames carrying two hosts' IP
    addresses reached a pull request, and every new commit re-broke CI faster
    than they could be scrubbed by hand.
    """
    workflow = read(".github/workflows/sanitize-imports.yml")

    assert "pull_request:" in workflow
    assert '- "database/**"' in workflow, "only report imports need scrubbing"

    # The default checkout on a pull request is a detached merge commit, which
    # cannot be pushed back.
    assert "github.event.pull_request.head.ref" in workflow
    assert 'git push origin "HEAD:refs/heads/${HEAD_REF}"' in workflow

    # A fork's token is read-only, so there is nothing to push back with.
    assert "github.event.pull_request.head.repo.full_name == github.repository" in workflow

    # Without the token the push lands but the failed checks do not re-run,
    # leaving a red pull request on a clean tree. Say so.
    assert "the failed checks will not re-run on their own" in workflow

    # main keeps going through the pull-request action, not a direct push.
    assert "./.github/actions/propose-to-main" in workflow


def test_container_workflows_declare_bash():
    """`set -euo pipefail` needs bash, and container jobs default to sh.

    The self-hosted runner gives container jobs `sh`, which has no pipefail,
    so such a step exits 2 before running any of its own logic. That silently
    disabled the nightly storage prune for two nights and killed the first
    release dry run at its first step.
    """
    import glob
    import re

    offenders = []
    for path in sorted(glob.glob(str(ROOT / ".github" / "workflows" / "*.yml"))):
        body = Path(path).read_text(encoding="utf-8")
        if "image:" not in body or "pipefail" not in body:
            continue
        if not re.search(r"(?m)^\s*shell: bash\s*$", body):
            offenders.append(Path(path).name)

    assert not offenders, (
        f"container workflows using pipefail without declaring bash: {offenders}")


def test_wheel_does_not_require_a_spreadsheet_writer():
    """openpyxl reaches one call, which already tolerates its absence.

    pantheon.py wraps df.to_excel in try/except and warns, so a machine that
    only reads the CSV and JSON written beside it should not be made to
    install a spreadsheet writer.
    """
    builder = read("packaging/wheel/build_wheel.py")

    dependencies = builder.split("dependencies = [", 1)[1].split("]", 1)[0]
    assert "openpyxl" not in dependencies, "openpyxl belongs in an extra"
    assert '"pandas"' in dependencies, (
        "pandas is imported at module scope and used throughout; it is not "
        "optional without a refactor")

    assert "[project.optional-dependencies]" in builder
    assert 'reports = ["openpyxl"]' in builder


def test_wheel_offers_the_project_named_command():
    """"pantheon" is a taken name in Debian and Ubuntu.

    elementary OS ships a desktop environment called Pantheon, so those
    archives already carry a family of pantheon-* packages. Offering
    pantheon-gpu as well lets a distribution install only that one.
    """
    builder = read("packaging/wheel/build_wheel.py")
    scripts = builder.split("[project.scripts]", 1)[1].split("[tool.setuptools]", 1)[0]

    assert "pantheon = " in scripts
    assert "pantheon-gpu = " in scripts


def test_pypi_upload_is_on_by_default_and_runs_outside_the_container():
    """The publishing action is a Docker action.

    The release job runs inside a container, where that is not dependable, so
    the upload is a separate job. Since v1.2.0 a trusted publisher is
    configured on PyPI, so the upload rides along with every release by
    default; the input stays so a GitHub-and-apt-only release is still one
    untick away. PyPI versions are immutable, which is why the upload must
    skip duplicates: a release re-run would otherwise fail on the last step
    after everything else succeeded.
    """
    workflow = read(".github/workflows/release.yml")

    assert "publish_pypi:" in workflow
    pypi_input = workflow.split("publish_pypi:", 1)[1].split("type: boolean", 1)[0]
    assert "default: true" in pypi_input
    assert "id-token: write" in workflow

    # Bounded to this job: the jobs that follow it may legitimately use
    # containers of their own.
    publish = workflow.split("publish-pypi:", 1)[1].split("\n  publish-", 1)[0]
    assert "needs: release" in publish
    assert "container:" not in publish, (
        "a Docker action cannot be relied on inside a container job")
    assert "pypa/gh-action-pypi-publish" in publish
    assert "skip-existing: true" in publish


def test_debian_package_declares_honest_dependencies():
    """pandas and numpy are imported at module scope; pynvml and psutil are not.

    pantheon.py imports pynvml and psutil inside try/except and degrades when
    they are absent, so making them hard dependencies would force them onto
    installs that do not need them.
    """
    builder = read("packaging/deb/build_deb.py")

    depends = builder.split("Depends:", 1)[1].split("\n", 1)[0]
    assert "python3-numpy" in depends and "python3-pandas" in depends
    assert "g++" in depends and "make" in depends, (
        "the workloads compile on first run")
    assert "pynvml" not in depends and "psutil" not in depends

    recommends = builder.split("Recommends:", 1)[1].split("\n", 1)[0]
    assert "python3-pynvml" in recommends and "python3-psutil" in recommends
    assert "python3-openpyxl" in recommends

    # CUDA is not in Debian main, so the package cannot be in main either.
    assert "Section: contrib/utils" in builder


def test_apt_repository_is_signed_when_a_key_exists():
    """apt refuses an unsigned repository unless the user opts in."""
    builder = read("packaging/apt/build_repo.py")
    workflow = read(".github/workflows/release.yml")

    assert "InRelease" in builder and "Release.gpg" in builder
    assert "pantheon-archive-keyring.asc" in builder
    # A missing key must be loud, not silently produce something unusable.
    assert "unsigned" in builder
    assert "PANTHEON_APT_SIGNING_KEY" in workflow
    assert "the apt repository" in workflow

    # The repository is committed with the release page, so it reaches the site.
    assert "paths: docs/release.md docs/apt" in workflow


def test_release_ships_and_documents_the_debian_package():
    workflow = read(".github/workflows/release.yml")
    assert "packaging/deb/build_deb.py" in workflow
    assert "dist/pantheon-gpu_${{ env.VERSION }}_all.deb" in workflow
    # Built on dry runs too, so a broken package stops the release.
    build_step = workflow.split("Build the Debian package", 1)[1].split("- name:", 1)[0]
    assert "inputs.dry_run" not in build_step

    getting_started = read("docs/getting-started.md")
    assert 'signed-by=/usr/share/keyrings/pantheon-archive-keyring.asc' in getting_started
    assert "sudo apt install pantheon-gpu" in getting_started

    # The publishing step is skipped on a dry run, so the dry run indexes the
    # package itself. Otherwise the first apt indexing would be a real release.
    summary = workflow.split("Dry run summary", 1)[1]
    assert "packaging/apt/build_repo.py" in summary
    assert "the apt index would not list pantheon-gpu" in summary


def test_aur_package_builds_from_the_sdist():
    """The source repository is not a Python package.

    It carries no pyproject.toml -- the packaging metadata is generated at
    release time -- so a PKGBUILD pointed at a git tag cannot build it.
    """
    pkgbuild = read("packaging/aur/PKGBUILD")
    assert "pantheon_gpu-${pkgver}.tar.gz" in pkgbuild
    assert "archive/refs/tags" not in pkgbuild, "a git tag has no build system"
    assert "python-pandas" in pkgbuild and "python-numpy" in pkgbuild
    assert "python-pynvml" in pkgbuild.split("optdepends", 1)[1]


def test_release_publishes_container_images():
    """The image exists so a user never installs a toolkit.

    It must be built from the published wheel -- the bytes users download,
    not a build artifact -- smoke-tested before any push, and pushed under
    the version tag as well as latest. The job drives the host's docker
    daemon, so it cannot run in a container, and it checks out on the shared
    self-hosted workspace, so it reclaims root-owned leftovers first.
    """
    workflow = read(".github/workflows/release.yml")
    dockerfile = read("packaging/docker/Dockerfile.cuda")

    assert "publish-containers:" in workflow
    job = workflow.split("publish-containers:", 1)[1]
    assert "packages: write" in job
    assert "releases/download" in job, "build from the published wheel"
    assert "--platform mock --test baseline_metrics" in job
    assert job.index("docker run --rm") < job.index("docker push"), (
        "the image must be smoke-tested before anything is pushed")
    assert "chown -R" in job
    assert "ghcr.io/pantheongpu/pantheon" in workflow

    assert "FROM nvidia/cuda:" in dockerfile
    assert 'ENTRYPOINT ["pantheon"]' in dockerfile
    assert "--no-install-recommends" in dockerfile

    # The AMD image is a separate per-vendor variant, never a combined one:
    # each toolchain is a vendor-maintained base image, and a combined image
    # ships ~30GB of which any one user can use half.
    rocm = read("packaging/docker/Dockerfile.rocm")
    assert "FROM rocm/" in rocm
    assert 'ENTRYPOINT ["pantheon"]' in rocm
    assert "-rocm6.4" in job
    assert "latest-rocm" in job


def test_release_notes_list_what_changed():
    """Every release must say what changed.

    The notes are generated from the source repository's log since the
    previous tag -- the commit subjects there are written to carry exactly
    this weight -- so nobody has to remember a hand-kept changelog. A shallow
    checkout cannot see the previous tag and would silently produce empty
    notes, and a step gated on dry_run would let a broken changelog reach a
    real release unrehearsed.
    """
    workflow = read(".github/workflows/release.yml")

    checkout = workflow.split("Check out Pantheon source", 1)[1].split("- name:", 1)[0]
    assert "fetch-depth: 0" in checkout

    notes = workflow.split("Write the release notes", 1)[1].split("- name:", 1)[0]
    assert "Changes since" in notes
    assert "--sort=-v:refname" in notes
    assert "grep -v '^- Release '" in notes, "the version-bump commit is noise"
    assert "inputs.dry_run" not in notes

    publish = workflow.split("Publish release", 1)[1].split("- name:", 1)[0]
    assert "body_path: release-body.md" in publish


def test_release_submits_the_copr_build():
    """COPR was the one channel a release left behind.

    Every other channel updates from the single release dispatch; this job
    closes the gap. It must be skipped loudly rather than fail the release
    when the secret is missing, must rewrite the spec's version to the
    release being published, and must build the SRPM from the released
    sdist -- the bytes users download.
    """
    workflow = read(".github/workflows/release.yml")

    assert "publish-copr:" in workflow
    job = workflow.split("publish-copr:", 1)[1]
    assert "PANTHEON_COPR_CONFIG" in job
    assert "::warning::No PANTHEON_COPR_CONFIG" in job
    assert "packaging/rpm/pantheon-gpu.spec" in job
    # Read the spec itself, not just its mention in the workflow: a blanket
    # *.spec gitignore pattern once kept the file out of the commit while
    # every workflow reference to it looked healthy. CI only sees tracked
    # files, so this line is what turns that mistake into a red build.
    spec = read("packaging/rpm/pantheon-gpu.spec")
    assert spec.startswith("Name:           pantheon-gpu")
    assert "%pyproject_wheel" in spec
    assert 'sed -E -i "s/^(Version: *).*' in job
    assert "releases/download" in job, "build from the published sdist"
    assert "copr-cli build --nowait pantheon-gpu" in job


def test_channel_smoke_exercises_every_install_channel():
    """Every channel the docs point users at is reinstalled on a schedule.

    PyPI, the signed apt repository, COPR, and the GHCR image each get a
    pristine-environment install that must serve the latest released version
    and complete a mock run. The apt check must trust the repository through
    the published keyring alone: a signature bypass here would keep the check
    green while real users are refused.
    """
    workflow = read(".github/workflows/channel-smoke.yml")

    assert "schedule:" in workflow and "workflow_dispatch:" in workflow
    assert "website_utils/latest_release.py" in workflow, "the version anchor is the newest Pantheon release"
    assert "releases/latest" not in workflow.replace("# Not releases/latest", ""), "GitHub's latest release may belong to another program"

    assert 'pip install -q "pantheon-gpu==${VERSION}"' in workflow
    assert "pantheon-archive-keyring.asc" in workflow
    assert "signed-by=/usr/share/keyrings/pantheon-archive-keyring.asc" in workflow
    assert "trusted=yes" not in workflow, "the apt check must verify signatures"
    assert "dnf copr enable -y saqibkhanpantheongpu/pantheon-gpu" in workflow
    assert "ghcr.io/pantheongpu/pantheon:${VERSION}" in workflow
    assert "latest-rocm" in workflow
    assert workflow.count("--platform mock --test baseline_metrics") >= 4, (
        "every channel's install must actually run, not just resolve")


def test_docker_first_run_papercuts_stay_fixed():
    """The first fifteen minutes of a Docker user, pinned.

    Without PYTHONUNBUFFERED the container block-buffers to the docker pipe
    and the first run looks hung for the minute its kernels compile; without
    -t in the documented commands the same thing happens interactively. And
    the two errors a host without the NVIDIA Container Toolkit produces must
    appear verbatim on the install page, so the person who searches the
    error lands on the fix.
    """
    for name in ("Dockerfile.cuda", "Dockerfile.rocm"):
        assert "PYTHONUNBUFFERED=1" in read(f"packaging/docker/{name}"), name

    getting_started = read("docs/getting-started.md")
    assert "docker run --rm -t --gpus all" in getting_started
    assert "docker run --rm -t --device=/dev/kfd" in getting_started
    assert "failed to discover GPU vendor from CDI" in getting_started
    assert 'could not select device driver "" with' in getting_started
    assert "nvidia-ctk runtime configure --runtime=docker" in getting_started


def test_funding_manifest_is_published_and_points_at_the_source_repo():
    """docs/funding.json is the fundingjson.org manifest that funding
    directories (FLOSS/fund first) read. MkDocs copies it verbatim to
    https://pantheongpu.com/funding.json. The source repo verifies ownership
    through its .well-known pointer, so the two URLs must stay in sync."""
    manifest = json.loads(read("docs/funding.json"))
    assert manifest["version"].startswith("v1")
    assert manifest["entity"]["name"] == "PantheonGPU"
    assert manifest["entity"]["email"].endswith("@pantheongpu.com")
    assert manifest["entity"]["webpageUrl"]["url"] == "https://pantheongpu.com"
    (project,) = manifest["projects"]
    assert project["licenses"] == ["spdx:Apache-2.0"]
    assert project["repositoryUrl"]["url"] == "https://github.com/pantheongpu/pantheon"
    assert project["repositoryUrl"]["wellKnown"] == (
        "https://github.com/pantheongpu/pantheon/blob/main/.well-known/funding-manifest-urls"
    )
    channels = {channel["guid"] for channel in manifest["funding"]["channels"]}
    for plan in manifest["funding"]["plans"]:
        assert plan["status"] in {"active", "inactive"}
        assert set(plan["channels"]) <= channels
        assert len(plan.get("description", "")) <= 500
    assert len(manifest["entity"]["description"]) <= 2000
    assert len(project["description"]) <= 2000
    assert len(project["tags"]) <= 10


def test_identity_text_matches_the_raw_uuid_policy():
    """The site publishes the driver-reported GPU UUID as-is (2026-08-31).

    The history page and the column comment kept describing the earlier
    hashed pseudonym and promised the UUID is "never published", which was
    false for 659 rows. A privacy statement the data contradicts is worse
    than none."""
    for path in ("docs/gpu-history.md", "docs/js/tables.js", "docs/js/gpu-history.js",
                 "docs/benchmarks.md", "docs/community.md", "docs/methodology.md"):
        assert "never published" not in read(path).lower(), path
    assert "published as-is" in read("docs/gpu-history.md")


def test_release_page_carries_no_links_into_private_repositories():
    """Pasted release notes link to pull requests in the private repository.

    It has had two names; both are 404s for a visitor, and the v1.0.x notes
    still carried the older one after the script learned about the newer."""
    from website_utils.update_release_page import strip_private_links

    assert not re.search(r"github\.com/(?:saqibkh|pantheongpu)/pantheongpu/", read("docs/release.md"))
    assert strip_private_links(
        "* Fix paths by @saqibkh in https://github.com/saqibkh/pantheongpu/pull/9"
    ) == "* Fix paths by @saqibkh"
    assert strip_private_links(
        "**Full Changelog**: https://github.com/saqibkh/pantheongpu/compare/v1.0.7...v1.0.8"
    ) == "**Full Changelog**: `v1.0.7...v1.0.8`"
    assert strip_private_links(
        "* Thing by @x in https://github.com/pantheongpu/pantheongpu/pull/12"
    ) == "* Thing by @x"


def test_fault_map_examples_work_from_a_packaged_install():
    """--fault_map belongs to the workload binaries, not the pantheon command.

    The pages showed ./build/<test>, a path that exists only in a source
    checkout; pip, apt and COPR installs compile into the build cache."""
    for page in ("docs/tests/march_test.md", "docs/tests/galpat.md",
                 "docs/tests/memory_hammer.md", "docs/tests/memory_retention.md"):
        text = read(page)
        assert "--fault_map" in text, page
        assert ".cache/pantheongpu/builds" in text, page
        assert "./build/" in text, page
    for page in ("docs/tests/index.md", "docs/tests/galpat.md"):
        assert re.search(r"workload\s+binaries", read(page)), page


def test_history_card_picker_cannot_widen_the_page():
    """A <select> is as wide as its longest option; the card labels carry a
    UUID, so on a phone the history page scrolled sideways to 710px."""
    css = read("docs/css/extra.css")
    assert ".benchmark-controls select {" in css
    block = css.split(".benchmark-controls select {", 1)[1].split("}", 1)[0]
    assert "max-width: 100%" in block and "min-width: 0" in block


def test_release_mirrors_the_tag_to_the_source_repository():
    """Every page asks the GitHub API for pantheongpu/pantheon's latest release.

    The source repository carries the tag but had no release, so the header
    badge was empty and every visit logged a 404."""
    workflow = read(".github/workflows/release.yml")
    assert "repos/pantheongpu/pantheon/releases" in workflow
    assert "PANTHEON_SOURCE_REPO_TOKEN" in workflow
    assert "Mirror the release to the source repository" in workflow


def test_published_rows_carry_no_unmeasured_zero_scores():
    """A throughput of exactly zero is a workload that never ran, not a score."""
    from website_utils.generate_web_data import is_unmeasured

    zeros = [(row["gpu"], row["test"], row["version"]) for row in _published_rows()
             if is_unmeasured(row["test"], row["score"], row["unit"])]
    assert not zeros, zeros[:10]

    unsupported = json.loads(read("docs/assets/unsupported_workloads.json"))
    statuses = {entry["status"] for entry in unsupported}
    assert "NO_MEASUREMENT" in statuses
    assert all(entry["reason"] for entry in unsupported)


def test_published_vendor_is_never_unknown_for_a_named_card():
    unknown = sorted({row["gpu"] for row in _published_rows()
                      if str(row["manufacturer"]).lower() == "unknown"
                      and any(h in row["gpu"].lower() for h in ("nvidia", "geforce", "tesla", "amd", "radeon"))})
    assert not unknown, unknown


def test_explorer_labels_power_fallback_and_anonymous_cards():
    tables = read("docs/js/tables.js")
    assert "power only, no throughput" in tables
    assert '"no GPU ID"' in tables
    # An AMD driver with no unique id reports 0x0 (the RX 6700 XT): it is no id, as it is on the history page.
    uuid_cell = tables.split('if (key === "uuid")', 1)[1].split("if (key ===", 1)[0]
    assert "/^(0x)?0+$/i" in uuid_cell


def test_history_chart_is_transparent_in_dark_mode():
    history = read("docs/js/gpu-history.js")
    block = history.split("chart = new ApexCharts(target, {", 1)[1].split("theme:", 1)[0]
    assert 'background: "transparent"' in block


def test_site_metadata_is_tidy():
    mkdocs = read("mkdocs.yml")
    assert "copyright:" in mkdocs
    assert (ROOT / "docs/favicon.ico").exists(), "browsers request /favicon.ico unprompted"
    for page in ("docs/getting-started.md", "docs/fleet-validation.md", "docs/programs-support.md"):
        assert "| PantheonGPU" not in read(page).split("---", 2)[1], page
    assert "title: Test Documentation" in read("docs/tests/index.md")
    assert "title: Research and Reports" in read("docs/reports.md")


def test_docs_prose_uses_no_em_dashes():
    offenders = []
    for path in sorted((ROOT / "docs").glob("**/*.md")):
        if path.name == "release.md":
            continue  # generated from GitHub release notes
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if "\u2014" in line:
                offenders.append(f"{path.relative_to(ROOT)}:{number}")
    assert not offenders, offenders


def test_uninstall_covers_every_current_channel():
    page = read("docs/getting-started.md")
    script = read("docs/uninstall.sh")
    assert "sudo apt-get remove pantheon-gpu" in page
    assert "conda remove pantheon-gpu" in page
    assert "sudo dnf remove pantheon-gpu" in page
    assert "docker rmi ghcr.io/pantheongpu/pantheon" in page
    assert "Releases up to v1.0.19" in page
    assert "apt-get purge -y pantheon-gpu" in script
    assert "rpm -q pantheon-gpu" in script
    assert "/etc/apt/sources.list.d/pantheon.list" in script


def test_kernel_descriptions_match_the_kernels():
    memory_read = read("docs/tests/memory_read.md")
    assert "volatile" not in memory_read
    assert "128-bit" in memory_read and "16" in memory_read
    assert "does not yet execute" not in read("docs/ai-workloads.md")
    index = read("docs/tests/index.md")
    diagnostics = index.split("## Memory Diagnostics", 1)[1].split("## ", 1)[0]
    assert "ras_validator.md" in diagnostics
    assert "## Baseline" in index
    assert "Verification of workload output is on by default" in read("docs/getting-started.md")


def test_declared_memory_vendor_flows_from_report_to_explorer():
    """pantheon >= 1.2.1 records memory_type and memory_vendor per GPU, the
    vendor the board's VBIOS memory table declares. Older reports lack the keys
    and must publish N/A rather than a guess."""
    rows = _published_rows()
    assert all("memory_vendor" in row and "memory_type" in row for row in rows)
    assert all(row["memory_vendor"] and row["memory_type"] for row in rows)
    tables = read("docs/js/tables.js")
    assert 'key: "memory_vendor"' in tables and 'key: "memory_type"' in tables


def test_every_explorer_column_exists_in_the_published_rows():
    columns = read("docs/js/tables.js").split("];", 1)[0]
    # A "late" column is one a newer Pantheon fills in: it has no data until reports that carry it are published, and
    # the explorer keeps it out of the column chooser until then. Every other column must have a field today.
    keys = {key for line in columns.splitlines() if "late: true" not in line
            for key in re.findall(r'key:\s*"([a-z_]+)"', line)}
    row_keys = set(_published_rows()[0])
    missing = sorted(keys - row_keys)
    assert not missing, f"explorer columns with no data field: {missing}"


def _database_gpu_names():
    """Every raw GPU name in database/, with the run statuses it appears under."""
    import collections
    seen = collections.defaultdict(set)
    for path in (ROOT / "database").rglob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        if not isinstance(data, dict) or not data.get("test_results"):
            continue
        status = str(data.get("run_status", "complete")).lower()
        # gpu_static_info lists every GPU in the machine, including ones that
        # were never benchmarked (a CPU's integrated graphics next to the cards
        # under test). A card with no results has no data to lose, so only
        # cards that appear in test_results are accounted for here.
        tested = {row.get("GPU ID") for row in data["test_results"] if isinstance(row, dict)}
        for card in (data.get("gpu_static_info") or []):
            if isinstance(card, dict) and card.get("name"):
                if card.get("id") is not None and tested and card["id"] not in tested:
                    continue
                seen[card["name"]].add(status)
    return seen


def _asset_rows(asset):
    """Every {gpu, test, ...} record in a published asset, at any nesting.

    Distinct from `_published_rows`, which returns web_data.json whole; this
    one walks a named asset for the records inside it.
    """
    rows = []

    def walk(node):
        if isinstance(node, dict):
            if "gpu" in node and "test" in node:
                rows.append(node)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(json.loads(read(f"docs/assets/{asset}")))
    return rows


def _published_gpu_names():
    return {row["gpu"] for row in _asset_rows("web_data.json")}


def test_every_gpu_in_the_database_is_accounted_for():
    """A card's data may be excluded, but never without a reason that holds.

    The pipeline drops records in two legitimate ways and neither is visible
    from the published assets: a `run_status` of partial/failed/incomplete is
    skipped outright, and `GPU_NAME_ALIASES` folds a card's reported name into
    a public one. Both are correct, and both make a raw database name absent
    from `web_data.json` without anything being wrong.

    That invisibility costs real time. Reading the two files side by side, a
    GH200 partial run and an aliased H100 both look exactly like a flagship
    card whose measurements were silently lost. This asserts the accounting
    instead: every reported name is published, aliased to something published,
    or appears only in runs the generator is documented to skip.

    It fails when a card's data genuinely stops reaching the site.
    """
    from website_utils.generate_web_data import normalize_gpu_name

    published = _published_gpu_names()
    skipped_statuses = {"partial", "failed", "incomplete"}
    unaccounted = {}
    for name, statuses in _database_gpu_names().items():
        if name in published or normalize_gpu_name(name) in published:
            continue
        if statuses and statuses <= skipped_statuses:
            continue                      # only ever seen in runs we skip
        unaccounted[name] = sorted(statuses)

    assert not unaccounted, (
        "GPU(s) present in database/ reach neither web_data.json nor a "
        "documented exclusion (alias, or partial/failed/incomplete run): "
        f"{unaccounted}"
    )


def test_every_measured_workload_is_accounted_for():
    """A (card, workload) result reaches the site, or is excluded for a reason.

    Five mechanisms legitimately keep a result out of `web_data.json`, and none
    of them leaves a trace in the published assets:

    * `run_status` partial/failed/incomplete -- the whole report is skipped
    * `GPU_NAME_ALIASES` -- the card is published under a different name
    * `MULTI_GPU_TESTS` -- a multi-GPU workload that did not run is left out; a
      measured one is published under its name plus the machine's GPU count
    * `is_retired_metric` -- a unit naming work the run's release never did
    * `is_unmeasured` -- a throughput of exactly zero goes to the unsupported
      list rather than under a real card as a fake worst result

    Each is correct in isolation and together they make the published data
    impossible to reconcile against `database/` by reading it. Establishing
    that 28 apparently-missing pairs were all deliberate took walking the
    generator: 14 were the excluded collectives, and 14 were A40 results whose
    AI units are retired below v1.0.19 -- visible in the data only as a dozen
    different unit names all reporting the same ~404M score from the shared
    pre-v1.0.19 kernel.

    This asserts the sum rather than any one rule, so it keeps holding when a
    rule changes and fails when a result stops being covered by any of them.
    """
    from website_utils.generate_web_data import (
        MULTI_GPU_TESTS, is_retired_metric, is_unmeasured,
        normalize, normalize_gpu_name, to_float,
    )

    published = {(row["gpu"], re.sub(r" \(\d+ GPUs\)$", "", row["test"]))
                 for row in _asset_rows("web_data.json")}
    unsupported = {(row.get("gpu"), row.get("test"))
                   for row in _asset_rows("unsupported_workloads.json")}

    unaccounted = {}
    for path in (ROOT / "database").rglob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        if not isinstance(data, dict) or not data.get("test_results"):
            continue
        if str(data.get("run_status", "complete")).lower() in {
                "partial", "failed", "incomplete"}:
            continue
        cards = {c.get("id"): c.get("name")
                 for c in (data.get("gpu_static_info") or []) if isinstance(c, dict)}
        for row in data["test_results"]:
            if not isinstance(row, dict):
                continue
            gpu = normalize_gpu_name(cards.get(row.get("GPU ID"), ""))
            test = row.get("Test Name")
            if not test or gpu == "Unknown GPU":
                continue
            if (gpu, test) in published or (gpu, test) in unsupported:
                continue
            if normalize(test, "").lower() in MULTI_GPU_TESTS and not to_float(row.get("Score")) > 0:
                continue
            unit, version = row.get("Unit"), row.get("Version")
            if is_retired_metric(unit, version):
                continue
            if is_unmeasured(test, row.get("Score"), unit):
                continue
            unaccounted.setdefault((gpu, test), (unit, version))

    assert not unaccounted, (
        "measured (card, workload) result(s) reach neither published asset and "
        f"match no documented exclusion: {unaccounted}"
    )


def test_memory_names_are_not_labelled_as_sizes():
    """memory_vendor and memory_type are names, not quantities.

    formatCellValue matched on `key.includes("memory")`, which caught all
    four memory_* fields and appended "MiB" to every one. It never showed
    because each published run predates v1.2.1 and left the vendor and type
    null; the release that fills them would have rendered "Samsung MiB".
    """
    tables_js = read("docs/js/tables.js")

    assert 'key === "memory_peak" || key === "memory_total"' in tables_js
    assert 'key.includes("memory")' not in tables_js


def test_every_version_literal_matches_the_latest_release():
    """The homepage said "v1.2.0 now on PyPI, apt, COPR and Docker" two
    releases after 1.2.0, while every channel served 1.2.2. The release page
    is generated, so it is the reference; everything that quotes a version
    must agree with it, and the release workflow rewrites them together."""
    import sync_version_strings as svs

    latest = svs.latest_release_version(ROOT)
    assert svs.drift(latest, ROOT) == {}
    workflow = read(".github/workflows/release.yml")
    assert 'sync_version_strings.py --version "$VERSION"' in workflow
    for path in ("docs/index.md", "docs/getting-started.md",
                 "packaging/rpm/pantheon-gpu.spec", "packaging/docker/Dockerfile.cuda",
                 "packaging/docker/Dockerfile.rocm"):
        assert path in workflow, f"{path} is rewritten but not staged for the release-page PR"



def test_install_page_covers_conda_forge_and_the_github_action():
    """conda-forge has carried pantheon-gpu since 2026-09-28 and the GitHub
    Action was published the day before, and for days neither was mentioned
    anywhere a user would look. A channel that exists and is not on the install
    page might as well not exist."""
    import re as _re

    page = read("docs/getting-started.md")
    conda = _re.search(r'=== "conda"(.*?)(?=\n=== |\n## )', page, _re.S)
    assert conda, "the conda tab should exist"
    assert "conda install -c conda-forge pantheon-gpu" in conda.group(1)
    # Same rule as the other packaged routes: nobody who installed a package
    # is told to run the source entry point.
    assert "python3 pantheon.py" not in conda.group(1)
    # conda-forge follows PyPI by hours or days, so the tab must not promise a
    # version: a literal here would be wrong after every release.
    assert not _re.search(r"\b\d+\.\d+\.\d+\b", conda.group(1)), conda.group(1)

    action = page.split("## Check a runner's GPUs in GitHub Actions", 1)
    assert len(action) == 2, "the GitHub Actions section should exist"
    section = action[1].split("\n## ", 1)[0]
    assert "uses: pantheongpu/gpu-health-check@v0" in section
    assert "self-hosted" in section
    assert "github.com/marketplace/actions/pantheon-gpu-health-check" in section

    assert "PyPI, conda-forge, apt, COPR and Docker" in read("docs/index.md")


def test_integrations_page_is_reachable_and_carries_no_copy_of_the_source():
    mkdocs = read("mkdocs.yml")
    page = read("docs/integrations.md")

    # Integrations is the second step of getting started, not a section of its
    # own: the two pages share the Getting Started tab, and both keep their URL.
    assert (
        "  - Getting Started:\n"
        "    - Install and first run: getting-started.md\n"
        "    - Integrations: integrations.md\n"
    ) in mkdocs
    # Anchored on the newline: the nested entry above ends with the same text.
    assert "\n  - Integrations: integrations.md\n" not in mkdocs
    assert "[Integrations](integrations.md)" in read("docs/getting-started.md")
    # The files live in the source repository. The page links to them there,
    # and this repository keeps no copy that could drift.
    for path in ("integrations/pantheon_node_check.py", "integrations/slurm",
                 "integrations/nhc", "integrations/reframe"):
        assert f"https://github.com/pantheongpu/pantheon/" in page
        assert path in page
    copies = [p for p in ROOT.rglob("pantheon_node_check.py") if ".git" not in p.parts]
    assert copies == []
    # A run that tested nothing must never read as a pass.
    assert "It is never a pass" in page
    assert "NO GPU TESTED" in page


def test_header_logo_is_sharp_on_dense_screens():
    """icon.png was 77 px wide, which a dense screen scales up and blurs."""
    from PIL import Image

    icon = Image.open(ROOT / "docs" / "assets" / "icon.png")
    width, height = icon.size
    assert width == height
    assert width >= 128


def test_readme_describes_the_current_release_flow():
    """The README said the source was private and told readers to install
    `pantheongpu_1.0.18_amd64.deb`, three releases after the package was
    renamed `pantheon-gpu_<ver>_all.deb` and the source went public. It must
    not name the retired package, call the source private, or pin a version
    that goes stale at the next release."""
    readme = read("README.md")

    assert not re.search(r"pantheongpu_[^\s\"']*_amd64\.deb", readme)
    assert not re.search(
        r"(?is)\bsource\b[^.\n]{0,80}\bprivate\b|\bprivate\b[^.\n]{0,80}\bsource\b",
        readme,
    ), "the source is public at pantheongpu/pantheon"
    assert "private `pantheongpu/pantheongpu`" not in readme
    assert "[`pantheongpu/pantheon`](https://github.com/pantheongpu/pantheon)" in readme
    assert "pantheon-gpu_<version>_all.deb" in readme
    # The only version literals left are the historical v1.0.19 boundary and
    # the documented "tag like" example for the legacy mirror.
    assert not re.search(r"VERSION=\d", readme)
    assert set(re.findall(r"(?<![\d.])v?\d+\.\d+\.\d+(?![\d.])", readme)) <= {"v1.0.19", "1.0.19"}
    # The legacy mirror is described as legacy, not as how releases ship.
    assert "Mirror Pantheon Releases (legacy)" in readme
    assert "Publishing a Release" in readme


def test_no_step_condition_reads_a_variable_defined_only_in_its_own_env():
    """A step's own `env:` is not visible to its `if:`.

    The Docker Hub push gated itself on `env.DOCKERHUB_TOKEN != ''` while
    setting DOCKERHUB_TOKEN only in that step's `env:`, so the condition was
    always false and the push could never run. The value has to be resolved
    where the `if:` can see it: the workflow or job `env:`, or $GITHUB_ENV.
    """
    import yaml

    offenders = []
    checked = 0
    for path in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
        text = path.read_text(encoding="utf-8")
        workflow = yaml.safe_load(text)
        workflow_env = set((workflow.get("env") or {}))
        for job_name, job in (workflow.get("jobs") or {}).items():
            job_env = set((job.get("env") or {}))
            scripts = "\n".join(str(st.get("run", "")) for st in job.get("steps") or [])
            exported = set(re.findall(r"(\w+)=[^\n]*\$GITHUB_ENV", scripts))
            visible = workflow_env | job_env | exported
            for step in job.get("steps") or []:
                condition = step.get("if")
                if condition is None:
                    continue
                checked += 1
                own_env = set((step.get("env") or {}))
                for name in re.findall(r"\benv\.(\w+)", str(condition)):
                    if name in own_env and name not in visible:
                        offenders.append(
                            f"{path.name}:{job_name}:{step.get('name')}: env.{name}")

    assert checked, "no step conditions were inspected"
    assert not offenders, offenders


def test_docker_hub_push_is_gated_by_a_step_output_not_its_own_env():
    """A step's `if` cannot see that step's own `env:`, so the old
    `if: env.DOCKERHUB_TOKEN != ''` was always false and the push never ran."""
    workflow = read(".github/workflows/release.yml")

    assert "if: ${{ env.DOCKERHUB_TOKEN != '' }}" not in workflow
    assert "id: dockerhub" in workflow
    assert '"enabled=true" >> "$GITHUB_OUTPUT"' in workflow
    gate, push = workflow.split("- name: Push the same tags to Docker Hub", 1)
    assert "if: ${{ steps.dockerhub.outputs.enabled == 'true' }}" in push.split("run:", 1)[0]
    # The secret is exposed to the check and the push, not to the whole job.
    assert workflow.count("DOCKERHUB_TOKEN: ${{ secrets.DOCKERHUB_TOKEN }}") == 2


def test_workflows_never_splice_event_data_into_shell_scripts():
    """`${{ inputs.* }}` and `${{ github.event.* }}` inside a run: block are
    expanded before the shell parses the script, so a crafted value runs as
    code. They have to arrive through env: and be read as "$VAR"."""
    import yaml

    for path in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
        workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
        for job_name, job in workflow["jobs"].items():
            for step in job.get("steps", []):
                script = step.get("run", "")
                for expression in re.findall(r"\$\{\{(.*?)\}\}", script, re.S):
                    assert not re.search(
                        r"\b(inputs|github\.event|github\.head_ref|github\.ref_name"
                        r"|steps\.[\w-]+\.outputs)\b", expression), (
                        f"{path.name}:{job_name}: '{expression.strip()}' is "
                        "interpolated into a run: script; pass it through env:")
    assert 'requested="$REF"' in read(".github/workflows/release.yml")


def test_benchmark_table_clears_the_pager_on_an_empty_result():
    """With no matching rows renderTable returned before renderPager, so the
    old "1-100 of N" bar and Prev/Next stayed next to "No results found"."""
    tables_js = read("docs/js/tables.js")

    empty = tables_js.split("No results found", 1)[1].split("return;", 1)[0]
    assert "renderPager(0, 0, 0, 1)" in empty


def test_xlsx_export_reads_numbers_out_of_unit_suffixed_strings():
    """vram is "12288 MB" in the data; Number() of that is NaN, which left the
    whole VRAM (MiB) column blank in the workbook."""
    tables_js = read("docs/js/tables.js")

    assert "function xlsxNumber(raw)" in tables_js
    row_fn = tables_js.split("function xlsxRow(", 1)[1].split("function xlsxHeader", 1)[0]
    assert "xlsxNumber(raw)" in row_fn
    assert not re.search(r"(?<!xlsx)Number\(raw\)",
                         row_fn.split("col.key in XLSX_COLUMN_UNITS", 1)[1])
    assert 'vram: "MiB"' in tables_js.split("const XLSX_COLUMN_UNITS", 1)[1].split("};", 1)[0]


def test_history_labels_every_real_gpu_id_not_just_nvidia_uuids():
    """AMD cards carry ids such as 0xfd3d6d912de3c917; only a card with no id
    (or the 0x0 placeholder) is "no GPU ID"."""
    history_js = read("docs/js/gpu-history.js")

    assert 'card.startsWith("GPU-") ? card' not in history_js
    assert "hasGpuId(card) ? card : \"no GPU ID\"" in history_js
    assert "0x0*" in history_js


def _scoring_changes_in_history_script():
    """{release: {workloads}} read out of SCORING_CHANGES in gpu-history.js."""
    script = read("docs/js/gpu-history.js")
    block = re.search(r"const SCORING_CHANGES = \{(.*?)\n    \};", script, re.S)
    assert block, "gpu-history.js must define SCORING_CHANGES"
    changes = {}
    for release, names in re.findall(r'"(\d+\.\d+\.\d+)":\s*\[(.*?)\]', block.group(1), re.S):
        changes[release] = set(re.findall(r'"([a-z0-9_]+)"', names))
    return changes


def test_history_chart_and_methodology_list_the_same_scoring_changes():
    """The chart splits a card's history at a release that reworked a workload,
    and the methodology page tells readers which ones. Two lists would drift."""
    changes = _scoring_changes_in_history_script()
    assert changes, "SCORING_CHANGES is empty"

    methodology = read("docs/methodology.md")
    heading = "## Scores that changed between releases"
    assert heading in methodology
    section = methodology.split(heading, 1)[1].split("\n## ", 1)[0]
    documented = {}
    for line in section.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) == 3 and re.fullmatch(r"\d+\.\d+\.\d+", cells[0]):
            documented.setdefault(cells[0], set()).update(re.findall(r"`([a-z0-9_]+)`", cells[1]))

    assert documented == changes


def test_history_page_points_to_the_scoring_changes_and_series_are_split_by_them():
    history = read("docs/gpu-history.md")
    script = read("docs/js/gpu-history.js")

    assert "methodology.md#scores-that-changed-between-releases" in history
    assert "const epoch = scoringEpoch(test, run.version);" in script
    assert "const key = `${unit}|${duration}|${epoch}|${tuned}`;" in script
    assert "Do not compare a result with one from before the release that changed its workload" \
        in read("docs/methodology.md")


def _history_series(tmp_path, runs, card, test):
    """Which series gpu-history.js would draw, run under Node with a stub DOM."""
    data = tmp_path / "runs.json"
    data.write_text(json.dumps(runs), encoding="utf-8")
    result = subprocess.run(
        ["node", str(ROOT / "tests" / "gpu_history_harness.js"),
         str(ROOT / "docs" / "js" / "gpu-history.js"), str(data), card, test],
        capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def _run(test, version, score, date, unit="TFLOPS", duration=300, card="GPU-aaaa"):
    return {"card": card, "gpu": "NVIDIA Test Card", "test": test, "version": version, "score": score,
            "date": date, "unit": unit, "duration": duration}


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node to run the chart script")
def test_history_chart_draws_runs_at_a_changed_setting_as_their_own_series(tmp_path):
    cap = "power limit 298 W (default 350 W)"
    lock = "graphics clock locked at 85% of the clock the card sustains under load"
    runs = [_run("graph_replay", "1.2.5", 469.0, "2026-11-14 06:00:00"),
            {**_run("graph_replay", "1.2.5", 481.0, "2026-11-14 12:00:00"), "tuned": lock},
            {**_run("graph_replay", "1.2.5", 468.0, "2026-11-14 18:00:00"), "tuned": cap},
            _run("graph_replay", "1.2.5", 470.0, "2026-11-13 06:00:00")]
    out = _history_series(tmp_path, runs, "GPU-aaaa", "graph_replay")

    # Stock first, then each setting by name; the setting's runs never join the stock line.
    assert [s["name"] for s in out["series"]] == ["stock", lock, cap]
    assert [len(s["points"]) for s in out["series"]] == [2, 1, 1]
    assert "not on the leaderboard" in out["status"]

    # A card with stock runs only keeps its old, unlabelled series and no note about settings.
    plain = _history_series(tmp_path, [r for r in runs if "tuned" not in r], "GPU-aaaa", "graph_replay")
    assert [s["name"] for s in plain["series"]] == ["TFLOPS"]
    assert "not on the leaderboard" not in plain["status"]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node to run the chart script")
def test_history_chart_separates_a_reworked_workload_at_its_release(tmp_path):
    runs = [_run("voltage", "1.2.1", 9.1, "2026-09-01 10:00:00"),
            _run("voltage", "1.2.2", 9.2, "2026-09-12 10:00:00"),
            _run("voltage", "1.2.3", 30.2, "2026-10-14 10:00:00"),
            _run("voltage", "1.2.4", 30.1, "2026-11-01 10:00:00")]
    out = _history_series(tmp_path, runs, "GPU-aaaa", "voltage")

    assert [s["name"] for s in out["series"]] == ["before 1.2.3", "from 1.2.3"]
    assert [[p["version"] for p in s["points"]] for s in out["series"]] == [["1.2.1", "1.2.2"], ["1.2.3", "1.2.4"]]
    assert "scoring changed in Pantheon 1.2.3" in out["status"]
    assert "not comparable with earlier results" in out["status"]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node to run the chart script")
def test_history_chart_leaves_unchanged_workloads_and_one_sided_history_alone(tmp_path):
    runs = [_run("memory_read", "1.2.2", 500.0, "2026-09-12 10:00:00", unit="GB/s"),
            _run("memory_read", "1.2.3", 501.0, "2026-10-14 10:00:00", unit="GB/s"),
            _run("tensor_virus", "1.2.2", 17.9, "2026-09-12 10:00:00"),
            _run("tensor_virus", "1.2.2", 17.8, "2026-09-13 10:00:00"),
            _run("omni_virus", "1.2.3", 32.3, "2026-10-14 10:00:00"),
            _run("omni_virus", "1.2.3", 32.4, "2026-10-15 10:00:00")]

    for test, unit in (("memory_read", "GB/s"), ("tensor_virus", "TFLOPS"), ("omni_virus", "TFLOPS")):
        out = _history_series(tmp_path, runs, "GPU-aaaa", test)
        assert [s["name"] for s in out["series"]] == [unit], test
        assert "scoring changed" not in out["status"], test


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node to run the chart script")
def test_history_chart_treats_unreadable_versions_as_older_and_keeps_other_splits(tmp_path):
    runs = [_run("galpat", "Legacy", 7.0e9, "2026-08-01 10:00:00", unit="gallop-reads/s"),
            _run("galpat", "1.2.2", 6.9e9, "2026-09-12 10:00:00", unit="gallop-reads/s"),
            _run("galpat", "1.2.3", 6.5e9, "2026-10-14 10:00:00", unit="gallop-reads/s"),
            _run("galpat", "1.2.3", 6.4e9, "2026-10-14 12:00:00", unit="gallop-reads/s", duration=3600)]
    out = _history_series(tmp_path, runs, "GPU-aaaa", "galpat")

    names = [s["name"] for s in out["series"]]
    assert names == ["300 s, before 1.2.3", "300 s, from 1.2.3", "3600 s, from 1.2.3"]
    assert [p["version"] for p in out["series"][0]["points"]] == ["Legacy", "1.2.2"]


# --- the team page -------------------------------------------------------------------
# Programs that vet a startup (Google for Startups turned PantheonGPU down for "we could not
# verify information about your company's founding team") ask for a public page that names the
# team. These keep it findable, accurate and consistent with the structured data on it.

TEAM = {
    "Saqib Khan": ("CEO and Founder",
                   "https://www.linkedin.com/in/saqib-khan-2a0ab164/", "https://github.com/saqibkh"),
    "Maheen Khalid": ("Founding Engineer",
                      "https://www.linkedin.com/in/maheen-khalid-b8938a182/", "https://github.com/maheenkhalid96"),
    # No GitHub profile was given for him, so none is shown: the page links only what each person gave.
    "Shahab Khan": ("Accounts Manager",
                    "https://www.linkedin.com/in/shahab-khan-99068226/", None),
}


def test_team_page_names_the_team_with_their_roles_and_profiles():
    page = read("docs/team.md")
    for name, (role, linkedin, github) in TEAM.items():
        assert f"### {name}" in page, name
        assert role in page, role
        assert f"]({linkedin})" in page, f"{name}: LinkedIn"
        if github:
            assert f"]({github})" in page, f"{name}: GitHub"
    assert "| PantheonGPU" not in page.split("---", 2)[1]


def _nav_tabs():
    """The top-level entries of the navigation in mkdocs.yml, each with the lines nested under it."""
    nav = read("mkdocs.yml").split("\nnav:\n", 1)[1].split("\ntheme:", 1)[0]
    tabs, current = {}, None
    for line in nav.splitlines():
        if re.match(r"^  - \S", line):
            current = re.sub(r"^  - ([^:]+):.*", r"\1", line)
            tabs[current] = []
        elif current and line.strip():
            tabs[current].append(line)
    return tabs


def test_research_and_team_live_under_the_community_tab_not_as_tabs_of_their_own():
    tabs = _nav_tabs()
    assert "Community" in tabs and "Research" not in tabs and "Team" not in tabs, list(tabs)
    community = tabs["Community"]
    assert "    - Research:" in community
    assert "    - Team: team.md" in community
    assert "    - Programs & Support: programs-support.md" in community


def test_team_page_is_linked_from_home():
    home = read("docs/index.md")
    assert "](team/)" in home
    for name in TEAM:
        assert name in home, name


def test_team_page_structured_data_matches_the_visible_team():
    page = read("docs/team.md")
    block = page.split('<script type="application/ld+json">', 1)[1].split("</script>", 1)[0]
    data = json.loads(block)
    assert data["@type"] == "Organization" and data["name"] == "PantheonGPU"
    people = [data["founder"]] + data["member"]
    assert {p["name"] for p in people} == set(TEAM)
    for person in people:
        role, linkedin, github = TEAM[person["name"]]
        assert person["jobTitle"] == role
        assert set(person["sameAs"]) == {linkedin, github} - {None}
    # Only a real photograph is marked up as the person's image, and it has to be on the site.
    photo = data["founder"]["image"]
    assert photo.startswith("https://pantheongpu.com/assets/team/")
    assert (ROOT / "docs" / photo.removeprefix("https://pantheongpu.com/")).exists()
    assert all("image" not in member for member in data["member"])


def test_team_page_portraits_exist_are_small_carry_alt_text_and_no_camera_data():
    page = read("docs/team.md")
    images = re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", page)
    assert len(images) == len(TEAM), images
    for alt, src in images:
        path = ROOT / "docs" / src
        assert path.exists(), src
        assert path.stat().st_size < 100_000, f"{src} is large for an avatar"
        assert any(name in alt for name in TEAM), alt
    pil = pytest.importorskip("PIL.Image")
    with pil.open(ROOT / "docs/assets/team/saqib-khan.jpg") as photo:
        assert not photo.getexif(), "the photo must not carry location or camera metadata"


def test_team_page_names_the_legal_entity_behind_the_brand():
    # The registration documents a program asks for (a Certificate of Formation, an EIN letter) say
    # K Digital Systems LLC; the site and the applications say PantheonGPU. The page is where a reviewer
    # can link the two, in words and in the structured data.
    page = read("docs/team.md")
    assert "PantheonGPU is a project of K Digital Systems LLC" in page
    block = page.split('<script type="application/ld+json">', 1)[1].split("</script>", 1)[0]
    assert json.loads(block)["parentOrganization"]["name"] == "K Digital Systems LLC"


# --- The explorer's columns for Pantheon's newer fields ---------------------------------------

def _explorer(tmp_path, rows, cells=(), xlsx=None):
    """What tables.js would show for `rows`, run under Node with a stub DOM."""
    data = tmp_path / "explorer.json"
    data.write_text(json.dumps({"rows": rows, "cells": cells, "xlsx": xlsx}), encoding="utf-8")
    result = subprocess.run(
        ["node", str(ROOT / "tests" / "tables_columns_harness.js"), str(ROOT / "docs" / "js" / "tables.js"), str(data)],
        capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


# The explorer tests run the page's own script under Node. Where Node is missing they skip, except in CI, where a missing
# Node must fail: CI's container had none, so for a while these tests skipped there without anyone seeing it.
NEEDS_NODE = pytest.mark.skipif(shutil.which("node") is None and not os.environ.get("CI"),
                                reason="needs Node to run the explorer script")


@NEEDS_NODE
def test_every_field_the_generator_publishes_has_an_explorer_column(tmp_path):
    from website_utils import table_columns
    from website_utils.generate_web_data import DEVICE_SPEC_FIELDS, RUN_CONTEXT_FIELDS

    published = ({k for k, _ in RUN_CONTEXT_FIELDS} | {k for k, _ in DEVICE_SPEC_FIELDS}
                 | {"peak_bandwidth_gbs", "bandwidth_pct"} | set(table_columns.SPARSE_COLUMNS))
    out = _explorer(tmp_path, [])
    assert set(out["lateKeys"]) == published, sorted(set(out["lateKeys"]) ^ published)
    assert out["lateVisibleByDefault"] == []                    # hidden until someone asks for them
    # Every numeric column has a unit entry (for the cell and the spreadsheet header); the ones that hold words do not.
    words = {"vbios", "ecc_mode", "persistence_mode", "compute_mode", "mig_mode"} | set(table_columns.TEXT_COLUMNS)
    assert set(out["lateKeys"]) - set(out["lateUnitKeys"]) == words & set(out["lateKeys"])


def test_only_heat_readings_are_coloured_not_the_start_temperature_or_a_rated_limit():
    tables = read("docs/js/tables.js")
    heat = tables.split("const HEAT_COLORED = new Set([", 1)[1].split("]", 1)[0]
    assert set(re.findall(r'"([a-z_]+)"', heat)) == {"temp_max", "temp_mem", "temp_edge", "temp_hotspot"}
    # The colour is chosen by that set, not by a substring that would also catch start_temp and temp_slowdown.
    assert "HEAT_COLORED.has(col.key)" in tables and 'col.key.includes("temp")' not in tables


@NEEDS_NODE
def test_a_late_column_is_offered_only_once_a_published_row_has_it(tmp_path):
    plain = {"gpu": "NVIDIA Test", "test": "memory_read", "version": "1.2.4", "score": 1.0, "unit": "GB/s"}
    out = _explorer(tmp_path, [plain])
    assert "Mem Vendor" in out["chooser"] and "Avg Mem Clock" not in out["chooser"]
    assert not any(label in out["chooser"] for label in ("Power Violation", "% of Peak Memory BW", "VBIOS"))

    newer = dict(plain, version="1.2.5", mem_clock_avg=4928.2, bandwidth_pct=81.6, other_gpu_procs=0)
    out = _explorer(tmp_path, [plain, newer])
    assert {"Avg Mem Clock", "% of Peak Memory BW", "Other GPU Procs"} <= set(out["chooser"])
    assert "Power Violation" not in out["chooser"]              # still nothing for this one


@NEEDS_NODE
def test_late_cells_carry_the_right_unit_and_a_zero_is_shown_not_hidden(tmp_path):
    row = {"mem_clock_avg": 4928.2, "power_violation_s": 63.97, "throttle_thermal_s": 0.0, "temp_edge": 42.0,
           "start_power": 10.6, "other_gpu_procs": 0, "start_util": 0.0, "bandwidth_pct": 81.6,
           "peak_bandwidth_gbs": 320.1, "bus_width_bits": 256, "vbios": "90.04.96.00.02", "pcie_max_gen": 3}
    keys = list(row) + ["thermal_margin"]
    out = _explorer(tmp_path, [row], cells=[[0, key] for key in keys])
    shown = dict(zip(keys, out["cells"]))
    assert shown["mem_clock_avg"] == "4928.2 MHz"
    # "power_violation_s" holds seconds: the generic rule for keys containing "power" would have called it watts.
    assert shown["power_violation_s"] == "63.97 s" and shown["start_power"] == "10.6 W"
    assert shown["throttle_thermal_s"] == "0 s" and shown["start_util"] == "0 %" and shown["other_gpu_procs"] == "0"
    assert shown["temp_edge"] == "42 °C"
    assert shown["bandwidth_pct"] == "81.6 %" and shown["peak_bandwidth_gbs"] == "320.1 GB/s"
    assert shown["bus_width_bits"] == "256 bit" and shown["pcie_max_gen"] == "3"
    assert shown["vbios"] == "90.04.96.00.02"
    assert shown["thermal_margin"] == "N/A"                     # a row that has no value reads N/A


@NEEDS_NODE
def test_late_columns_export_as_numbers_with_the_unit_in_the_header(tmp_path):
    row = {"mem_clock_avg": 4928.2, "power_violation_s": 63.97, "other_gpu_procs": 0, "vbios": "90.04.96.00.02"}
    keys = ["mem_clock_avg", "power_violation_s", "other_gpu_procs", "vbios", "thermal_margin"]
    out = _explorer(tmp_path, [row], xlsx={"keys": keys, "row": 0})
    exported = dict(zip(out["xlsxHeader"], out["xlsxRow"]))
    assert len(out["xlsxHeader"]) == len(out["xlsxRow"]) == 5
    # Numbers stay numbers (a zero too), the VBIOS stays text, and an absent value is a blank, not "N/A".
    assert exported == {"Avg Mem Clock (MHz)": 4928.2, "Power Violation (s)": 63.97, "Other GPU Procs": 0,
                        "VBIOS": "90.04.96.00.02", "Thermal Margin (°C)": ""}


@NEEDS_NODE
def test_worked_out_columns_show_their_unit_and_words_show_as_words(tmp_path):
    row = {"unit": "GB/s", "efficiency": 4.1, "power_avg": 262.5, "power_pct_tdp": 75.0, "temp_avg": 61.0,
           "clock_pct_rated": 81.4, "mem_share": 99, "runs_count": 3, "run_spread_pct": 9.5, "host_ram_gb": 216,
           "pcie_tx_mbs": 12.5, "sm_throughput_pct": 17.5, "bound_by": "Memory", "run_quality": "Clean",
           "ras_status": "Warning", "ras_findings": 0, "virtualization": "Bare metal", "ecc_mode": "Disabled"}
    keys = list(row)[1:]
    out = _explorer(tmp_path, [row], cells=[[0, key] for key in keys])
    shown = dict(zip(keys, out["cells"]))
    # "power_pct_tdp" holds a percentage: the generic rule for keys containing "power" would have called it watts.
    assert shown["power_pct_tdp"] == "75 %" and shown["power_avg"] == "262.5 W" and shown["temp_avg"] == "61 \u00b0C"
    assert shown["clock_pct_rated"] == "81.4 %" and shown["mem_share"] == "99 %" and shown["run_spread_pct"] == "9.5 %"
    assert shown["runs_count"] == "3" and shown["host_ram_gb"] == "216 GB" and shown["pcie_tx_mbs"] == "12.5 MB/s"
    assert shown["sm_throughput_pct"] == "17.5 %" and shown["ras_findings"] == "0"
    assert shown["bound_by"] == "Memory" and shown["run_quality"] == "Clean" and shown["ras_status"] == "Warning"
    assert shown["virtualization"] == "Bare metal" and shown["ecc_mode"] == "Disabled"
    # Efficiency is in the unit of the row's own throughput, not always MB/J.
    assert shown["efficiency"] == "4.1 MB/J"


@NEEDS_NODE
def test_efficiency_is_labelled_by_the_throughput_unit_it_came_from(tmp_path):
    rows = [{"unit": "GB/s", "efficiency": 4.1}, {"unit": "TFLOPS", "efficiency": 93.4}, {"unit": "MAPS", "efficiency": 2.0},
            {"unit": "GB/s", "efficiency": "N/A"}]
    out = _explorer(tmp_path, rows, cells=[[i, "efficiency"] for i in range(len(rows))])
    assert out["cells"] == ["4.1 MB/J", "93.4 GFLOPS/W", "2 MAPS per W", "N/A"]


@NEEDS_NODE
def test_worked_out_columns_export_numbers_for_numbers_and_text_for_words(tmp_path):
    row = {"power_avg": 262.5, "power_pct_tdp": 75.0, "runs_count": 3, "run_quality": "Thermal throttled, Shared GPU",
           "bound_by": "Latency"}
    keys = ["power_avg", "power_pct_tdp", "runs_count", "temp_avg", "run_quality", "bound_by"]
    out = _explorer(tmp_path, [row], xlsx={"keys": keys, "row": 0})
    exported = dict(zip(out["xlsxHeader"], out["xlsxRow"]))
    assert exported == {"Avg Power (W)": 262.5, "% of TDP (%)": 75.0, "Runs on Card": 3, "Avg Temp (\u00b0C)": "",
                        "Run Quality": "Thermal throttled, Shared GPU", "Bound By": "Latency"}


# --- The explorer's column order, and the workload command column -------------------------------------------------

def _every_column_offered(tmp_path):
    """The chooser for a row that carries every newer field, so no column is held back for want of data."""
    from website_utils import table_columns
    from website_utils.generate_web_data import DEVICE_SPEC_FIELDS, RUN_CONTEXT_FIELDS

    row = {"gpu": "NVIDIA Test", "test": "memory_read", "version": "1.2.5", "score": 1.0, "unit": "GB/s"}
    row.update({key: 1 for key, _ in RUN_CONTEXT_FIELDS})
    row.update({key: 1 for key, _ in DEVICE_SPEC_FIELDS})
    row.update({key: 1 for key in table_columns.SPARSE_COLUMNS})
    row.update(peak_bandwidth_gbs=320.1, bandwidth_pct=81.6, command="memory_read 0 300 99 --verify")
    return _explorer(tmp_path, [row])


@NEEDS_NODE
def test_the_column_chooser_groups_columns_by_what_they_describe(tmp_path):
    layout = _every_column_offered(tmp_path)["chooserLayout"]
    groups = [item["group"] for item in layout if "group" in item]
    assert groups == ["Workload", "Result", "Run", "GPU memory", "Clocks", "Power", "Temperature", "Throttling",
                      "GPU load", "PCIe", "Errors", "Profiler", "Host", "Card"]

    def columns_of(title):
        names, inside = [], False
        for item in layout:
            if "group" in item:
                inside = item["group"] == title
            elif inside:
                names.append(item["col"])
        return names

    # Every memory column is in one place. They used to sit in nine, one of them directly after the host CPU columns.
    memory = columns_of("GPU memory")
    assert set(memory) == {
        "Total Memory", "VRAM", "Mem Type", "Mem Vendor", "Memory Bus Width", "Rated Mem Clock", "Peak Memory BW",
        "Peak Memory", "Avg Mem Clock", "Max Mem Clock", "% of Peak Memory BW", "Mem Temp", "Avg Mem Temp",
        "Start Mem Used", "Start Mem Clock"}, memory
    elsewhere = [item["col"] for item in layout if "col" in item and item["col"] not in memory]
    # "Memory Share" is how much of the card's memory the run was told to use: a setting of the run, so it sits with Run.
    assert not [c for c in elsewhere if re.search(r"\bMem\b|Memory|VRAM", c) and c not in {"Memory Share", "Memory Throughput"}], elsewhere
    assert columns_of("Host") == ["Host Load (1m)", "Host CPU Util", "Busiest Host Core", "Host CPU Clock",
                                  "Peak Host CPU Util", "Host CPU", "Host CPU Cores", "Host RAM", "Kernel", "Virtualization",
                                  "Provider", "Instance Type"]
    assert columns_of("Run") == ["Duration", "Date", "Run Quality", "Workload command", "Driver", "Toolkit",
                                 "Memory Share", "Runs on Card", "Run Spread"]
    assert columns_of("Errors") == ["Error Status", "Error Findings"]
    assert columns_of("Profiler") == ["SM Throughput", "Memory Throughput", "DRAM Throughput", "L2 Hit Rate", "Occupancy",
                                      "Bound By"]


@NEEDS_NODE
def test_every_explorer_column_is_defined_once_and_the_default_view_keeps_its_columns(tmp_path):
    out = _every_column_offered(tmp_path)
    assert len(out["colKeys"]) == len(set(out["colKeys"])), "a column is defined twice"
    assert len(out["chooser"]) == len(out["colKeys"])           # every column sits in some group
    # Grouping moves columns; it must not change which ones the table opens with. GPU Model stays first because the
    # stylesheet lets that column wrap, by position.
    assert set(out["defaultVisible"]) == {
        "GPU Model", "Vendor", "Test Name", "Ver", "Throughput", "Duration", "Date", "Peak Memory", "Mem Vendor",
        "Avg Clock", "Peak Power", "Energy", "TDP (W)", "Peak Temp", "Avg GPU Util", "Run Quality", "Error Status"}
    assert out["defaultVisible"][0] == "GPU Model"
    assert "Workload command" not in out["defaultVisible"]     # long, so offered but not on


@NEEDS_NODE
def test_the_workload_command_shows_as_text_and_exports_as_text(tmp_path):
    row = {"gpu": "NVIDIA Test", "command": "omni_virus 0 150 99 --verify"}
    out = _explorer(tmp_path, [row, {"gpu": "NVIDIA Old"}], cells=[[0, "command"], [1, "command"]],
                    xlsx={"keys": ["command"], "row": 0})
    assert out["cells"] == ["omni_virus 0 150 99 --verify", "N/A"]      # a report that recorded none reads N/A
    assert out["xlsxHeader"] == ["Workload command"] and out["xlsxRow"] == ["omni_virus 0 150 99 --verify"]


def test_the_workload_command_keeps_the_arguments_and_drops_the_directory():
    from website_utils.generate_web_data import workload_command

    def line(text):
        return workload_command({"Command Lines": text})

    assert line("./build/omni_virus 0 150 99 --verify") == "omni_virus 0 150 99 --verify"
    # Older reports carry the machine's own paths; none of that is published.
    assert line("/home/ubuntu/pantheon/build/transformer_virus 0 300 50 --verify") == "transformer_virus 0 300 50 --verify"
    assert line("/home/ubuntu/.cache/pantheongpu/builds/1.0.18/cuda-80/memory_thermal_asym 0 300 50 --verify") \
        == "memory_thermal_asym 0 300 50 --verify"
    assert line("./build/cache_latency 1 60 99 --init_pattern crosstalk --verify") \
        == "cache_latency 1 60 99 --init_pattern crosstalk --verify"
    assert line("") is None and line(None) is None and workload_command({}) is None


def test_published_commands_carry_no_directory_and_every_row_after_1_0_10_has_one():
    rows = json.loads(read("docs/assets/web_data.json"))
    commands = [row["command"] for row in rows if row.get("command")]
    shape = re.compile(r"^[a-z0-9_]+ \d+ \d+ \d+( --[a-z_]+( [a-z_0-9]+)?)*$")
    assert [c for c in commands if not shape.match(c)][:5] == []     # a program name and its arguments, nothing else
    leaked = [c for c in commands if "/" in c or "\\" in c or "home" in c.lower()]
    assert leaked == [], leaked[:5]

    # Pantheon 1.0.10 and earlier left the command out of some reports; every later release records it.
    def release(row):
        return tuple(int(part) for part in re.findall(r"\d+", str(row.get("version"))))

    later = [row for row in rows if release(row) > (1, 0, 10)]
    assert later and all(row.get("command") for row in later), \
        [(r["gpu"], r["test"], r["version"]) for r in later if not r.get("command")][:5]


def test_the_methodology_says_what_the_workload_command_is_and_is_not():
    page = read("docs/methodology.md")
    assert "Workload command" in page
    assert "not the `pantheon` command" in page

