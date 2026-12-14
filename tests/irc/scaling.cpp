// SPDX-License-Identifier: GPL-2.0-only
// Follow up long formatting-run wall-clock outliers with thread CPU time.
#include "filter.h"
#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <ctime>
#include <iostream>
#include <string>
#include <vector>

static long long cpu_ns()
{
    timespec ts{};
    if (clock_gettime(CLOCK_THREAD_CPUTIME_ID, &ts))
        std::abort();
    return ts.tv_sec * 1000000000LL + ts.tv_nsec;
}

int main(int argc, char**)
{
    using Clock = std::chrono::steady_clock;
    const std::vector<size_t> sizes = argc == 1
        ? std::vector<size_t>{8192, 16384, 32768, 65536, 131072}
        : std::vector<size_t>{64, 256, 512, 1024, 2048, 4096, 8192, 16384, 32768,
                              40960, 49152, 57344, 65536, 73728, 98304, 131072};
    std::cout << "pass,bytes,wall_ns,cpu_ns\n";
    for (unsigned pass = 0; pass < 3; ++pass)
    {
        for (size_t i = 0; i < sizes.size(); ++i)
        {
            // Reverse the middle sweep to distinguish size from order.
            const size_t n = sizes[pass == 1 ? sizes.size() - 1 - i : i];
            const auto body = "a" + std::string(n - 5, '\x02') + "😀";
            std::vector<long long> wall, cpu;
            for (int j = -2; j < 15; ++j)
            {
                const auto t = Clock::now();
                const auto c = cpu_ns();
                const auto result = stripemoji::filter(body);
                const auto spent = cpu_ns() - c;
                const auto elapsed = std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - t);
                if (result.outcome != stripemoji::Outcome::Changed || result.replacement.size() != n-4)
                    return 1;
                if (j >= 0)
                {
                    cpu.push_back(spent);
                    wall.push_back(elapsed.count());
                }
            }
            std::sort(cpu.begin(), cpu.end());
            std::sort(wall.begin(), wall.end());
            std::cout << pass << ',' << n << ',' << wall[7] << ',' << cpu[7] << '\n';
        }
    }
}
