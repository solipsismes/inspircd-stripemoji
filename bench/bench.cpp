// SPDX-License-Identifier: GPL-2.0-only
// Build once for normal timing and once with COUNT_ALLOCATIONS for memory probes.
#include "filter.h"

#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <new>
#include <string>
#include <sys/resource.h>
#include <vector>

#ifdef COUNT_ALLOCATIONS
namespace
{
size_t calls = 0, requested = 0;
}
void* operator new(std::size_t n)
{
    ++calls;
    requested += n;
    if (void* p = std::malloc(n ? n : 1))
        return p;
    throw std::bad_alloc();
}
void* operator new[](std::size_t n) { return ::operator new(n); }
void operator delete(void* p) noexcept { std::free(p); }
void operator delete[](void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }
void operator delete[](void* p, std::size_t) noexcept { std::free(p); }
#endif

namespace
{
using namespace stripemoji;
using Bytes = std::string_view;

std::string repeat(size_t n, Bytes unit)
{
    std::string text;
    text.reserve(n);
    while (n - text.size() >= unit.size())
        text += unit;
    text.append(n - text.size(), 'x');
    return text;
}

struct Work
{
    const char* name;
    std::string text;
};

std::vector<Work> inputs(size_t n)
{
    return {
        {"ascii", std::string(n, 'a')},
        {"multilingual", repeat(n, "é字אب語")},
        {"sparse", std::string(n/2, 'x') + "😀" + std::string(n/2 - 4, 'x')},
        {"dense", repeat(n, "😀")},
        {"composite", "x" + repeat(n - 1, "🧑🏻‍❤️‍💋‍🧑🏼")},
        {"failed_prefix", repeat(n, "🧑🏻‍❤️‍💋‍x")},
        {"malformed", repeat(n, "\xf0\x80\x80\xed\xa0\x80")},
        {"tag_run", "🏴" + repeat(n - 4, "\U000e0067")},
        {"zwj_run", std::string((n - 4) % 3, ' ') + "😀" + repeat(n - 4 - (n - 4) % 3, "\u200d")},
        {"format_run", "a" + repeat(n - 5, "\x02") + "😀"},
        {"urls", "😀 " + repeat(n - 5, "https://a.org/例?q=1 ")},
        {"ambiguous", std::string(n - 8, 'a') + "1😀\u20e3"},
    };
}

#ifndef COUNT_ALLOCATIONS
long peak_kib()
{
    rusage usage{};
    if (getrusage(RUSAGE_SELF, &usage))
        std::abort();
#ifdef __APPLE__
    return usage.ru_maxrss / 1024;
#else
    return usage.ru_maxrss;
#endif
}
#endif

void measure(const Work& item, size_t n)
{
    const auto& text = item.text;
    if (text.size() != n)
        std::abort();
    const auto outcome = filter(text).outcome;
#ifdef COUNT_ALLOCATIONS
    calls = requested = 0;
    const auto probe = filter(text);
    const auto allocations = calls, bytes = requested;
    if (probe.outcome != outcome || (outcome == Outcome::Unchanged && calls))
        std::abort();
    std::cout << item.name << ',' << n << ',' << allocations << ',' << bytes << '\n';
#else
    using Clock = std::chrono::steady_clock;
    // The ASCII fast path takes only a few nanoseconds on short inputs.
    // Aggregate enough work to keep a sample well above timer resolution.
    const size_t batch_bytes = Bytes(item.name) == "ascii" ? 262144 : 1024;
    const size_t batch = std::max<size_t>(1, batch_bytes / n);
    const size_t samples = n <= 4096 ? 301 : 101;
    auto run = [&] {
        for (size_t j = 0; j < batch; ++j)
        {
            const auto result = filter(text);
            if (result.outcome != outcome || result.reason == Reason::Resource)
                std::abort();
        }
    };
    for (unsigned i = 0; i < 12; ++i)
        run();
    std::vector<double> times;
    times.reserve(samples);
    double total = 0;
    for (size_t i = 0; i < samples; ++i)
    {
        const auto start = Clock::now();
        run();
        const auto elapsed = std::chrono::duration<double, std::nano>(Clock::now() - start);
        const double ns = elapsed.count() / static_cast<double>(batch);
        times.push_back(ns);
        total += ns;
    }
    std::sort(times.begin(), times.end());
    auto quantile = [&](size_t p) { return times[(samples * p + 99) / 100 - 1]; };
    const double mib = static_cast<double>(samples * n) * 1e9 / (1048576.0 * total);
    std::cout << item.name << ',' << n << ',' << samples << ',' << batch << ','
              << quantile(50) << ',' << quantile(95) << ',' << quantile(99) << ','
              << mib << ',' << peak_kib() << '\n';
#endif
}
}

int main()
{
    std::cout << std::fixed << std::setprecision(3);
    for (size_t n = 64; n <= 65536; n *= 2)
        for (const auto& item : inputs(n))
            measure(item, n);
}
