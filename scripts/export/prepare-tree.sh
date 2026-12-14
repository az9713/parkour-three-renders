# Copies Gostev's source to ~/parkour/export and adds export hooks to the COPY only.
set -e
P=/mnt/c/Users/simon/Downloads/cplusplus_3d_style_petergpt
rm -rf ~/parkour/export; cp -r $P/cpp-3d-styles/films/parkour ~/parkour/export; cd ~/parkour/export
python3 - <<'PY'
def sub(f,*prs):
    t=open(f).read()
    for a,b in prs:
        assert t.count(a)==1,(f,a,t.count(a)); t=t.replace(a,b)
    open(f,'w').write(t)
# body: keep the cloth or skin colour as well as the normal
sub('src/mesh.h',
 ('inline static SurfaceSink sink=nullptr;','inline static SurfaceSink sink=nullptr;\n inline static vector<V> tint;'),
 ('if(sink){a[k].c=norm;continue;}','if(sink){if(!k)tint.assign(a.size(),V{});V q=norm.z>0?-norm:norm;tint[k]=shader(float(i)/n,float(j)/m,a[k].p,q);a[k].c=norm;continue;}'))
sub('reveal/model.hpp',('struct Point {V p,n;float u=0,v=0;};','struct Point {V p,n;float u=0,v=0;V c{};int part=0;};'))
sub('reveal/actor.hpp',('float(i)/everyU,float(j)/everyV});','float(i)/everyU,float(j)/everyV,pk::Raster::tint[k],material});'))
sub('reveal/head.cpp',
 ('s.skull.z-scale*q.z},{n.x,n.y,-n.z}});','s.skull.z-scale*q.z},{n.x,n.y,-n.z},0,0,{v.albedo.x,v.albedo.y,v.albedo.z},int(v.material)+5});'))
# sets: world-space geometry hooks
sub('units/return/raster.hpp',
 ('struct Draw {','inline void (*hookTri)(Vertex,Vertex,Vertex)=nullptr;inline bool hookFront=false;\nstruct Draw {'),
 (' void tri(Vertex a,Vertex b,Vertex c) {',' void tri(Vertex a,Vertex b,Vertex c) {\n  if(hookTri){hookFront=overlay;hookTri(a,b,c);return;}'),
 (' void stroke(V a,V b,V n,C c){',' void stroke(V a,V b,V n,C c){\n  if(hookTri){quad(a-n,a+n,b+n,b-n,c);return;}'))
sub('units/descent/descent.cpp',
 ('struct Frame {','inline void (*hookQuad)(Vertex,Vertex,Vertex,Vertex,Mat)=nullptr;\nstruct Frame {'),
 ('void quad(Vertex a,Vertex b,Vertex c,Vertex d,Mat m){','void quad(Vertex a,Vertex b,Vertex c,Vertex d,Mat m){\n  if(hookQuad){hookQuad(a,b,c,d,m);return;}'))
sub('units/crossing/chamber.hpp',
 ('struct Film {','inline void (*hookQuad)(Vertex,Vertex,Vertex,Vertex)=nullptr;\nstruct Film {'),
 ('void quad(Vertex a,Vertex b,Vertex c,Vertex d){','void quad(Vertex a,Vertex b,Vertex c,Vertex d){if(hookQuad){hookQuad(a,b,c,d);return;}'))
PY
cp $P/scripts/export/*.cpp $P/scripts/export/*.hpp .
