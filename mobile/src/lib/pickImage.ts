import * as ImagePicker from "expo-image-picker";
import { Platform } from "react-native";
import type { PickedImage } from "./api";

export const MAX_MB = 10;

export type PickResult =
  | { kind: "picked"; image: PickedImage }
  | { kind: "cancelled" }
  | { kind: "denied" }
  | { kind: "wrongFile" }
  | { kind: "tooLarge" };

/** Takes a photo or picks one from the library. iPhones store HEIC: the picker hands over a JPEG copy, the
 * format the server and the model accept; PNG files stay PNG. Nothing is cropped or resized. */
export async function pickImage(source: "camera" | "library"): Promise<PickResult> {
  if (source === "camera" && Platform.OS !== "web") {
    const permission = await ImagePicker.requestCameraPermissionsAsync();
    if (!permission.granted) return { kind: "denied" };
  }
  const options: ImagePicker.ImagePickerOptions = {
    mediaTypes: ["images"],
    quality: 1,
    exif: false,
    allowsEditing: false,
    preferredAssetRepresentationMode: ImagePicker.UIImagePickerPreferredAssetRepresentationMode.Compatible,
  };
  let result: ImagePicker.ImagePickerResult;
  try {
    result =
      source === "camera" ? await ImagePicker.launchCameraAsync(options) : await ImagePicker.launchImageLibraryAsync(options);
  } catch {
    return { kind: source === "camera" ? "denied" : "wrongFile" };
  }
  if (result.canceled || !result.assets?.length) return { kind: "cancelled" };
  const asset = result.assets[0];
  const mime = (asset.mimeType ?? "").toLowerCase();
  const isPng = mime === "image/png" || /\.png$/i.test(asset.fileName ?? asset.uri);
  const isJpeg = mime === "image/jpeg" || mime === "image/jpg" || /\.jpe?g$/i.test(asset.fileName ?? asset.uri);
  // The library may still offer a format the server cannot read (GIF, WebP...).
  if (!isPng && !isJpeg && mime && !mime.startsWith("image/heic") && !mime.startsWith("image/heif")) {
    return { kind: "wrongFile" };
  }
  if (asset.fileSize && asset.fileSize > MAX_MB * 1024 * 1024) return { kind: "tooLarge" };
  const type = isPng ? "image/png" : "image/jpeg";
  const base = (asset.fileName ?? `${source === "camera" ? "camera" : "image"}-${Date.now()}`).replace(/\.[^.]+$/, "");
  return {
    kind: "picked",
    image: {
      uri: asset.uri,
      name: `${source === "camera" && !asset.fileName ? `camera-${Date.now()}` : base}.${isPng ? "png" : "jpg"}`,
      type,
      size: asset.fileSize,
      width: asset.width,
      height: asset.height,
    },
  };
}
