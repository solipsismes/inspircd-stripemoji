// SPDX-License-Identifier: GPL-2.0-only
#include "filter.h"
#include "scan.h"

#include <utility>

namespace stripemoji
{
namespace
{
using namespace detail;
constexpr View projections[] = {View::Core, View::Conventional};

Result reject(Reason reason) noexcept
{
    return {Outcome::Ambiguous, reason, {}};
}

struct Summary
{
    size_t invalid = 0;
    bool blank = true;
};

Summary inspect(Bytes bytes, View mode) noexcept
{
    Cursor cursor(bytes, mode);
    Summary result;
    while (cursor.pos < bytes.size())
    {
        const Scalar cp = cursor.take();
        result.invalid += cp == Invalid;
        if (result.blank && !whitespace(cp))
            result.blank = false;
    }
    return result;
}

bool disagree(Bytes input, View mode) noexcept
{
    Cuts raw(input, View::Raw), projected(input, mode);
    for (;;)
    {
        const auto offset = raw.next();
        if (offset != projected.next())
            return true;
        if (offset == Done)
            return false;
    }
}

Result evaluate(Bytes input)
{
    bool formatted = false, ascii = true;
    for (const char c : input)
    {
        const unsigned byte = static_cast<unsigned char>(c);
        ascii &= byte < 128;
        formatted |= byte < 32;
    }
    if (ascii)
        return {};

    Cuts removed(input, View::Raw);
    size_t offset = removed.next();
    if (offset == Done)
    {
        if (formatted)
        {
            const auto invalid = inspect(input, View::Raw).invalid;
            for (View mode : projections)
                if (Cuts(input, mode).next() != Done || inspect(input, mode).invalid != invalid)
                    return reject(Reason::Formatting);
        }
        return {};
    }

    std::string result;
    result.reserve(input.size());
    size_t start = 0;
    do
    {
        if (offset != start)
            result.append(input.data() + start, offset - start);
        start = offset + 1;
        offset = removed.next();
    } while (offset != Done);
    result.append(input.data() + start, input.size() - start);

    const auto after = inspect(result, View::Raw);
    if (after.blank)
        return {Outcome::Empty, Reason::Whitespace, {}};
    if (url_conflict(input, result, View::Raw))
        return reject(Reason::Url);
    if (formatted)
        for (View view : projections)
            if (url_conflict(input, result, view))
                return reject(Reason::Url);

    const auto before = inspect(input, View::Raw);
    if (after.invalid < before.invalid)
        return reject(Reason::RecombinedUtf8);
    if (Cuts(result, View::Raw).next() != Done)
        return reject(Reason::NewSequence);
    if (formatted)
    {
        for (View view : projections)
        {
            if (inspect(input, view).invalid != before.invalid ||
                inspect(result, view).invalid != after.invalid ||
                formatting_changed(input, result, view) || disagree(input, view) ||
                Cuts(result, view).next() != Done)
                return reject(Reason::Formatting);
        }
    }
    return {Outcome::Changed, Reason::None, std::move(result)};
}
}

Result filter(std::string_view body) noexcept
{
    try
    {
        return evaluate(body);
    }
    catch (...)
    {
        return reject(Reason::Resource);
    }
}
}
