const fileTypeColorMap: [RegExp, string][] = [
  [/\.pdf$/i, "bg-red-50 border-red-300"],
  [/\.(docx?|odt|rtf)$/i, "bg-blue-50 border-blue-300"],
  [/\.(md|txt|markdown)$/i, "bg-green-50 border-green-300"],
  [/\.(zip|rar|7z|tar|gz|tgz)$/i, "bg-orange-100 border-orange-300"],
  [
    /\.(jpg|jpeg|png|gif|bmp|webp|svg|ico)$/i,
    "bg-yellow-100 border-yellow-300",
  ],
  [/\.(pptx?|odp)$/i, "bg-red-100 border-red-300"],
];

export const fileTypeColor = (filename: string): string =>
  fileTypeColorMap.find(([pattern]) => pattern.test(filename))?.[1] ??
  "bg-white border-gray-300";
