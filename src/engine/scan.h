// SPDX-License-Identifier: GPL-2.0-only
#pragma once

#include <cstddef>
#include <cstdint>
#include <string_view>

namespace stripemoji::detail
{
using Bytes = std::string_view;
using Scalar = std::uint32_t;
inline constexpr Scalar Invalid = 0x110000;
inline constexpr Scalar End = Invalid + 1;
inline constexpr size_t Done = Bytes::npos;
enum class View { Raw, Core, Conventional };

size_t formatting(Bytes bytes, View view) noexcept;

// The position always identifies a visible byte in the underlying string, or its end.
// Cursors can be copied for bounded lookahead without materializing a projection.
struct Cursor
{
    Bytes bytes;
    View view;
    size_t pos = 0;
    size_t last_end = 0;

    Cursor(Bytes source, View mode) noexcept;
    void skip() noexcept;
    unsigned byte() const noexcept { return pos == bytes.size() ? 256 : static_cast<unsigned char>(bytes[pos]); }
    void advance() noexcept;
    Scalar take() noexcept;
    Scalar peek() const noexcept { auto copy = *this; return copy.take(); }
};

bool whitespace(Scalar cp) noexcept;

// Yield the original offsets of all selected bytes, skipping hidden formatting.
class Cuts
{
    Cursor scan;
    Cursor emit;
    enum class Left { Boundary, Removed, Other };
    Left left = Left::Boundary;
    bool find() noexcept;

public:
    Cuts(Bytes text, View view) noexcept : scan(text, view), emit(scan) {}
    size_t next() noexcept;
};

bool url_conflict(Bytes before, Bytes after, View view) noexcept;
bool formatting_changed(Bytes before, Bytes after, View view) noexcept;
}
