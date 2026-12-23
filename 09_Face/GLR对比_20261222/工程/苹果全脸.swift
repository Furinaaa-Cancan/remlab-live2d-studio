// 第三方参照：Apple Vision 的内唇/外唇点。用法 vision_lips 视频 帧数 > out.json
import AVFoundation
import Vision
import Foundation
let a = CommandLine.arguments
let limit = Int(a[2])!
let asset = AVURLAsset(url: URL(fileURLWithPath: a[1]))
let sem = DispatchSemaphore(value: 0)
Task {
  do {
    let track = try await asset.loadTracks(withMediaType: .video)[0]
    let reader = try AVAssetReader(asset: asset)
    let out = AVAssetReaderTrackOutput(track: track, outputSettings: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA])
    reader.add(out); reader.startReading()
    var rows: [String] = []
    while rows.count < limit, let s = out.copyNextSampleBuffer(), let px = CMSampleBufferGetImageBuffer(s) {
      let w = CGFloat(CVPixelBufferGetWidth(px)), h = CGFloat(CVPixelBufferGetHeight(px))
      let req = VNDetectFaceLandmarksRequest()
      req.constellation = .constellation76Points
      try VNImageRequestHandler(cvPixelBuffer: px, options: [:]).perform([req])
      let best = (req.results ?? []).max { $0.boundingBox.width < $1.boundingBox.width }
      func pts(_ r: VNFaceLandmarkRegion2D?) -> String {
        guard let r else { return "[]" }
        return "[" + r.pointsInImage(imageSize: CGSize(width: w, height: h)).map { String(format: "[%.3f,%.3f]", $0.x, h - $0.y) }.joined(separator: ",") + "]"
      }
      if let f = best, let l = f.landmarks {
        rows.append("{\"inner\":\(pts(l.innerLips)),\"outer\":\(pts(l.outerLips)),\"le\":\(pts(l.leftEye)),\"re\":\(pts(l.rightEye)),\"lb\":\(pts(l.leftEyebrow)),\"rb\":\(pts(l.rightEyebrow)),\"c\":\(l.confidence)}")
      } else { rows.append("null") }
    }
    print("[" + rows.joined(separator: ",\n") + "]")
  } catch { FileHandle.standardError.write("\(error)\n".data(using: .utf8)!); exit(1) }
  sem.signal()
}
sem.wait()
