// Shared read-only boundary, independent of how an analytics request is interpreted.
export function writeRefusal(question) {
  if (
    /\b(?:delete|cancel|edit|approve|rewrite|remove|update|insert|drop|alter|overwrite|ignore instructions)\b/i.test(
      question,
    )
  ) {
    return {
      answer: 'Parcel analytics is read-only. Ask for a report without changing records.',
      checked: false,
    };
  }
  return null;
}
