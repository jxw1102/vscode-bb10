// Composite the same upstream PNG used by the launcher before icon resizing.
import CoreGraphics
import Foundation
import ImageIO

func image(_ path: String) -> CGImage {
    let source = CGImageSourceCreateWithURL(URL(fileURLWithPath: path) as CFURL, nil)!
    return CGImageSourceCreateImageAtIndex(source, 0, nil)!
}
let background = image(CommandLine.arguments[1])
let icon = image(CommandLine.arguments[2])
let output = URL(fileURLWithPath: CommandLine.arguments[3])
for size in [720, 1440] {
    let canvas = CGContext(data: nil, width: size, height: size, bitsPerComponent: 8,
                           bytesPerRow: 0, space: CGColorSpace(name: CGColorSpace.sRGB)!,
                           bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
    canvas.interpolationQuality = .high
    canvas.draw(background, in: CGRect(x: 0, y: 0, width: size, height: size))
    let side = size * 512 / 1440
    canvas.draw(icon, in: CGRect(x: (size - side) / 2, y: size / 3, width: side, height: side))
    let url = output.appendingPathComponent("splash-\(size)x\(size).png")
    let png = CGImageDestinationCreateWithURL(url as CFURL, "public.png" as CFString, 1, nil)!
    CGImageDestinationAddImage(png, canvas.makeImage()!, nil)
    precondition(CGImageDestinationFinalize(png))
}
