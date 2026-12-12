const viewableExtensions = new Set([
  "pdf",
  "txt",
  "text",
  "md",
  "markdown",
  "csv",
  "tsv",
  "json",
  "xml",
  "yaml",
  "yml",
  "log",
  "html",
  "htm",
  "css",
  "jpg",
  "jpeg",
  "png",
  "gif",
  "bmp",
  "webp",
  "svg",
  "ico",
]);

export const isViewableFile = (filename: string): boolean => {
  const extension = filename.split(".").pop()?.toLowerCase() ?? "";
  return viewableExtensions.has(extension);
};
