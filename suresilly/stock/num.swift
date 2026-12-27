import AppKit
// swift num.swift "text" size out.png : one line in Apple's system font, semibold, at the phone's 3x scale
let a = CommandLine.arguments, size = Double(a[2])!
let f = NSFont.systemFont(ofSize: size, weight: a.count > 4 && a[4] == "bold" ? .bold : .semibold)
let s = NSAttributedString(string: a[1], attributes: [.font: f, .foregroundColor: NSColor.black])
let w = Int(ceil(s.size().width * 3)) + 24, h = Int(ceil(s.size().height * 3))
let r = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: w, pixelsHigh: h, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: r)
let c = NSGraphicsContext.current!.cgContext; c.scaleBy(x: 3, y: 3); c.setShouldSmoothFonts(false); s.draw(at: NSPoint(x: 4, y: 0)); NSGraphicsContext.current!.flushGraphics()
try! r.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: a[3]))
