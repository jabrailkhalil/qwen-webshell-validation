
// I use the upstream Web Shell spec's existing mock daemon and helpers.
test.use({ hasTouch: true, viewport: { width: 393, height: 852 } });
test('measure the rotated folder picker', async ({page}, testInfo) => {
  const scenario = hostScenario(LOCAL_CWD, {
    '/srv/': Array.from({length: 8}, (_, i) => 'project-'+i),
    '/srv/project-0/': ['child'],
  });
  scenario.capabilities.features = [
    ...workspaceFeatures, 'native_directory_picker', 'git_workspace_clone',
  ];
  await installHost(page, scenario, testInfo);
  await gotoSourceShell(page);
  await page.getByRole('button', {name:'Toggle menu'}).tap();
  await page.getByRole('button', {name:'Add workspace', exact: true}).tap();
  const dialog = addWorkspaceDialog(page);
  const items = dialog.getByRole('option');
  const add = dialog.getByRole('button', {name:'Add this folder'});
  const cancel = dialog.getByRole('button', {name:'Cancel', exact:true});
  await expect(items).toHaveCount(8);
  const measure = async (label: string, button: Locator) => {
    const data = await button.evaluate(async (el: HTMLElement) => {
      await document.fonts.ready;
      await Promise.all(document.getAnimations().filter(a =>
        a.effect?.getTiming().iterations !== Infinity).map(a => a.finished.catch(()=>{})));
      const entry = await new Promise<IntersectionObserverEntry>(resolve => {
        const obs = new IntersectionObserver(([record])=>{obs.disconnect();resolve(record)});
        obs.observe(el);
      });
      const b = el.getBoundingClientRect();
      const bounds = (r: DOMRectReadOnly)=>[r.x,r.y,r.width,r.height,r.right,r.bottom];
      const clips: unknown[] = [];
      let visible = b.left>=0 && b.top>=0 && b.right<=innerWidth && b.bottom<=innerHeight;
      for(let node=el.parentElement;node;node=node.parentElement){
        const s=getComputedStyle(node);
        if(s.overflowX==='visible' && s.overflowY==='visible')continue;
        const r = node.getBoundingClientRect();
        clips.push([node.tagName,...bounds(r)]);
        visible = visible && b.left>=r.left && b.right<=r.right && b.top>=r.top && b.bottom<=r.bottom;
      }
      const hits = [b.left+8,b.x+b.width/2,b.right-8].flatMap(x=>
        [b.top+2,b.y+b.height/2,b.bottom-2].map(y=>el.contains(document.elementFromPoint(x,y))));
      return {viewport:[innerWidth,innerHeight], ratio:entry.intersectionRatio,
        bounds:bounds(b), observer:bounds(entry.boundingClientRect),
        intersection:bounds(entry.intersectionRect), visible, hits, clips};
    });
    console.log("MEASURE",label,JSON.stringify(data));
  };
  await measure("portrait-add",add);
  await items.first().tap();
  await expect(items).toHaveCount(1);
  await expect(items).toHaveText('child/');
  await page.setViewportSize({width:852,height:393});
  await page.waitForFunction(()=>window.innerWidth===852);
  await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
  await measure('rotated-row',items.first());
  await measure('rotated-add',add);
  await measure('rotated-cancel',cancel);
  // Layout experiment only. I keep both project revisions untouched.
  await add.evaluate(el=>{ for(const child of el.parentNode!.querySelectorAll('button')){
    child.style.flex='1 1 0%';
  }});
  await measure('equal-width-add',add);
  await measure('equal-width-cancel',cancel);
  // Negative control. A one-pixel clip must be visible to the measurement.
  await add.evaluate(el=>{
    const f=el.parentElement!;
    f.style.overflow='hidden';
    el.style.transform='translateX(1px)';
  });
  await measure('clipped-add',add);
});
