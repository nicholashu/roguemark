// Shared character artwork for simulated, independent and party replays.
window.RogueSprites = {player(ctx,color,x,y,scale=1){
 // Keep the reference sprite's face, eye, tunic, feet and team-colored frame.
 // Shared tiles use smaller, separate sprites so every teammate stays visible.
 const pixel=(px,py,w,h,c)=>{ctx.fillStyle=c;ctx.fillRect(x+Math.round(px*scale),y+Math.round(py*scale),Math.max(1,Math.round(w*scale)),Math.max(1,Math.round(h*scale)))};
 pixel(1,1,22,1,color);pixel(1,26,22,1,color);pixel(1,1,1,26,color);pixel(22,1,1,26,color);
 pixel(6,4,11,10,'#eee4ce');pixel(13,6,3,3,'#263337');
 pixel(4,14,16,9,color);pixel(5,23,4,3,color);pixel(15,23,4,3,color);
}};
