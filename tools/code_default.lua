-- 언어 표시가 없는 코드 블록은 python 으로 본다 (구문 강조용)
function CodeBlock(b)
  if #b.classes == 0 then b.classes = {"python"} end
  return b
end
