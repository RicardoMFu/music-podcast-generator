const albums = [
  {
    id: "last-train",
    title: "末班回声",
    artist: "潮汐站台",
    genre: "氛围电子",
    labelColor: "#b85445",
    summary: "这张示例唱片从一拍规整的鼓声开始，三首曲子逐渐把重心交给越来越长的余音。",
    ending: "下次听到鼓停下来，可以先别急着跳曲，试着把注意力放到鼓点原来占着的位置。",
    evidence: [
      {
        title: "《空站台》里的鼓和低音",
        note: "第一段只有短促的底鼓。低音进来时，鼓的节奏没变，两条声部却让拍子有了前后深度。",
        script: "先听《空站台》开头。底鼓每次响过就收住，低音一进来，鼓点前后忽然有了距离。即使节奏原封不动，已经足够让这一段往前走了。",
      },
      {
        title: "《隧道慢行》的四拍空隙",
        note: "第二遍主旋律结束后，鼓声退了四拍。只有前一段旋律的混响留在原地。",
        script: "到了《隧道慢行》，第二遍主旋律走完，鼓声退了四拍。这里其实还有东西在响，是旋律的混响。听到它，你就会发现那四拍比想象中更长。",
      },
      {
        title: "《灯熄之前》把开头放远",
        note: "片尾再次出现第一首的合成器动机。这次没有鼓，动机的最后一个音拖得更久。",
        script: "最后的《灯熄之前》把第一首的合成器动机带了回来。鼓声没跟着回来，最后一个音又拖得更久。那个开场时用来推节奏的动机，到这里成了你听见的最后一件东西。",
      },
    ],
  },
  {
    id: "cracked-glass",
    title: "裂纹玻璃",
    artist: "时差落日",
    genre: "室内流行",
    labelColor: "#dbac55",
    summary: "钢琴和弦乐轮流撑住几段近距离的人声。两次重复的副歌可以听见两种不同的空间。",
    ending: "可以把两次副歌接着听，找一找哪一件乐器最先让你觉得房间变大了。",
    evidence: [
      {
        title: "《半格光》先让人声开口",
        note: "唱词在钢琴和弦之前起拍。每句的第一个音因此像从伴奏外面探出来。",
        script: "《半格光》的唱词起得比钢琴早一点，好像钢琴一直在接住歌手已经说出口的字。这个先后顺序给开头留了一点不稳定的感觉。",
      },
      {
        title: "《反射面》的两遍副歌",
        note: "第一遍副歌只保留单轨人声。第二遍进了中提琴，但旋律和速度都一样。",
        script: "《反射面》第二次唱到副歌时，唱法和速度都差不多。可以专门听人声旁边的中提琴，它让同一段旋律多了一条能跟着走的路线。",
      },
    ],
  },
  {
    id: "small-current",
    title: "微弱电流",
    artist: "砂纸俱乐部",
    genre: "器乐摇滚",
    labelColor: "#68a492",
    summary: "这张示例唱片用切分的吉他和延后的贝斯，给反复段落留出几个能记住的转折点。",
    ending: "这次可以倒回去重听同一段，先跟吉他数拍，第二遍再跟贝斯数。",
    evidence: [
      {
        title: "《静电》两把吉他错开落点",
        note: "一把吉他压在正拍上，另一把总晚半拍进入。它们用的音组相同。",
        script: "在《静电》开头，两把吉他弹的是同一组音。先响的声音压在正拍上，第二把等到半拍之后才进，所以你很容易听成一句话带着自己的回声走。",
      },
      {
        title: "《开关》把贝斯推迟",
        note: "重复段落第一遍没有低音。第二遍贝斯进了，但在乐句中间才找到根音。",
        script: "《开关》的贝斯直到重复段才来，而且又等了半个乐句才弹到根音。你会先感到地板有了重量，过一会儿才弄清楚它落在哪儿。",
      },
    ],
  },
];

const get = (id) => document.getElementById(id);
const albumList = get("album-list");
const evidenceList = get("evidence-list");
const generate = get("generate");
const draft = get("draft");
const download = get("download");
const draftStatus = get("draft-status");

const albumStates = new Map(albums.map((album) => [
  album.id,
  { chosen: new Set([0]), draft: "", generatedFrom: null },
]));
let selectedAlbum = albums[0];

function evidenceKey(state) {
  return [...state.chosen].sort((left, right) => left - right).join(",");
}

function showDraftStatus(message) {
  const state = albumStates.get(selectedAlbum.id);
  const stale = Boolean(state.draft.trim()) && state.generatedFrom !== null
    && state.generatedFrom !== evidenceKey(state);
  draftStatus.textContent = stale ? `线索已更新，稿件尚未重新生成。${message}` : message;
}

function updateDraftActions() {
  const hasDraft = Boolean(draft.value.trim());
  generate.textContent = hasDraft ? "重新生成初稿" : "生成口播初稿";
  get("generate-warning").hidden = !hasDraft;
  download.disabled = !hasDraft;
}

function updateEvidenceActions(state) {
  const selectedCount = state.chosen.size;
  generate.disabled = selectedCount === 0;
  get("evidence-count").textContent = selectedCount
    ? `已选 ${selectedCount} 条`
    : "请至少选择一条线索";
}

function selectAlbum(album) {
  selectedAlbum = album;
  const state = albumStates.get(album.id);
  for (const card of albumList.children) {
    card.setAttribute("aria-pressed", String(card.dataset.albumId === album.id));
  }

  get("album-title").textContent = album.title;
  get("album-info").textContent = `${album.artist} · ${album.genre}`;
  get("album-summary").textContent = album.summary;
  get("draft-album").textContent = `《${album.title}》`;
  draft.value = state.draft;
  showDraftStatus(state.draft.trim() ? "已恢复这张唱片的草稿。" : "草稿在本页暂存。");

  const evidenceCards = album.evidence.map((entry, index) => {
    const card = get("evidence-template").content.firstElementChild.cloneNode(true);
    const checkbox = card.querySelector("input");
    checkbox.checked = state.chosen.has(index);
    card.querySelector(".line-title").textContent = entry.title;
    card.querySelector(".line-note").textContent = entry.note;
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) {
        state.chosen.add(index);
      } else {
        state.chosen.delete(index);
      }
      updateEvidenceActions(state);
      showDraftStatus("草稿在本页暂存。");
    });
    return card;
  });

  evidenceList.replaceChildren(...evidenceCards);
  updateDraftActions();
  updateEvidenceActions(state);
}

function createDraft() {
  const album = selectedAlbum;
  const state = albumStates.get(album.id);
  if (!state.chosen.size) {
    return;
  }
  if (state.draft.trim() && !window.confirm("要用所选线索替换当前稿件吗？")) {
    return;
  }

  const paragraphs = album.evidence
    .filter((_, index) => state.chosen.has(index))
    .map((entry) => entry.script);
  draft.value = [
    `# 试听桌｜${album.artist}《${album.title}》`,
    "> 虚构唱片与听感示例。此稿根据所选线索由浏览器生成。",
    `今天我们来听${album.artist}的《${album.title}》。${album.summary.replace("示例唱片", "唱片")}`,
    ...paragraphs,
    album.ending,
  ].join("\n\n");
  state.draft = draft.value;
  state.generatedFrom = evidenceKey(state);
  updateDraftActions();
  draftStatus.textContent = `已用 ${paragraphs.length} 条线索生成初稿，可以继续编辑。`;
  draft.focus();
}

function downloadDraft() {
  if (!draft.value.trim()) {
    return;
  }
  const file = new Blob([draft.value.trimEnd(), "\n"], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(file);
  const link = document.createElement("a");
  link.href = url;
  link.download = `试听桌-${selectedAlbum.title}.md`;
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 5000);
  showDraftStatus("已导出口播稿。");
}

for (const album of albums) {
  const card = get("album-template").content.firstElementChild.cloneNode(true);
  card.dataset.albumId = album.id;
  card.style.setProperty("--label", album.labelColor);
  card.querySelector(".card-title").textContent = album.title;
  card.querySelector(".card-subtitle").textContent = `${album.artist} · ${album.genre}`;
  card.addEventListener("click", () => selectAlbum(album));
  albumList.append(card);
}
get("collection-count").textContent = `${albums.length} 张示例`;

generate.addEventListener("click", createDraft);
download.addEventListener("click", downloadDraft);
draft.addEventListener("input", () => {
  const state = albumStates.get(selectedAlbum.id);
  state.draft = draft.value;
  if (!state.draft.trim()) {
    state.generatedFrom = null;
  }
  updateDraftActions();
  showDraftStatus(state.draft.trim() ? "已暂存本页修改。" : "草稿在本页暂存。");
});

selectAlbum(selectedAlbum);
