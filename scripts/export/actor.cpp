// Writes the performer mesh: picture units (1600 wide, +y down, +z away), one file per frame.
// u32 points, u32 faces | f32 p[3] n[3] v[3] uv[2] (v = motion per frame, uv whole numbers = wire lines) | u8 rgb, part | u32 a,b,c
#include "reveal/model.hpp"
#include "reveal/actor.hpp"
#include <array>
#include <string>
static int cut(int f){return f<107?0:f<257?1:f<335?2:f<465?3:4;}
int main(int c,char**a){
 std::string dir=a[1];int first=atoi(a[2]),count=atoi(a[3]);bool stat=c>4;
 pk::Motion m;
 for(int f=first;f<first+count;f++){
  if(!m.M[f].live()){printf("%d 0 0\n",f);continue;}
  study::Sculpt s;s.body(f);
  // half-frame neighbour inside the same shot and the same head model
  auto ok=[&](int g){return g>=0&&g<554&&cut(g)==cut(f)&&m.M[g].live()&&((g<516)==(f<516))&&((g<521)==(f<521));};
  int d=ok(f+1)?1:ok(f-1)?-1:0;
  study::Sculpt n;if(d)n.body(f+.25*d);
  size_t P=s.points.size();bool same=d&&n.points.size()==P;
  pk::V lo(1e9,1e9,1e9),hi(-1e9,-1e9,-1e9);
  for(auto&p:s.points){lo={pk::min(lo.x,p.p.x),pk::min(lo.y,p.p.y),pk::min(lo.z,p.p.z)};hi={pk::max(hi.x,p.p.x),pk::max(hi.y,p.p.y),pk::max(hi.z,p.p.z)};}
  pk::Pose q=m.eval(f,0);
  printf("%d %zu %zu size %.4f same %d lo %.1f %.1f %.1f hi %.1f %.1f %.1f la %.1f %.1f %.1f ra %.1f %.1f %.1f hip %.1f %.1f %.1f head %.1f %.1f %.1f\n",f,P,s.faces.size(),s.size,same,
   lo.x,lo.y,lo.z,hi.x,hi.y,hi.z,q[pk::la].x,q[pk::la].y,q[pk::la].z,q[pk::ra].x,q[pk::ra].y,q[pk::ra].z,s.seat.x,s.seat.y,s.seat.z,s.skull.x,s.skull.y,s.skull.z);fflush(stdout);
  if(stat)continue;
  std::vector<float> v(P*11);std::vector<unsigned char> k(P*4);
  std::vector<int> mat(P);for(auto&t:s.faces)mat[t.a]=mat[t.b]=mat[t.c]=t.material;
  // runs of one material, matched by order with the neighbour instant
  auto runs=[](study::Sculpt&x){std::vector<int> m(x.points.size());for(auto&t:x.faces)m[t.a]=m[t.b]=m[t.c]=t.material;std::vector<std::array<size_t,3>> r;for(size_t i=0;i<m.size();i++)if(!i||m[i]!=m[i-1])r.push_back({i,0,size_t(m[i])});for(size_t i=0;i<r.size();i++)r[i][1]=(i+1<r.size()?r[i+1][0]:m.size())-r[i][0];return r;};
  std::vector<size_t> seg(P),from,nfrom;std::vector<char> same_;pk::Pose q0=m.eval(f,0),q1=m.eval(f,d?.25*d:0);
  if(d&&!same){auto A=runs(s),B=runs(n);bool al=A.size()==B.size();for(size_t i=0;i<A.size();i++){from.push_back(A[i][0]);nfrom.push_back(al?B[i][0]:0);same_.push_back(al&&A[i][1]==B[i][1]&&A[i][2]==B[i][2]);for(size_t k=0;k<A[i][1];k++)seg[A[i][0]+k]=i;}
   size_t ok=0;for(size_t i=0;i<P;i++)ok+=same_[seg[i]];printf("   frame %d: %zu of %zu points have exact motion\n",f,ok,P);}
  for(size_t i=0;i<P;i++){auto&p=s.points[i];pk::V w;
   if(same)w=(n.points[i].p-p.p)*(4.f*d);
   else if(d){ // head and hand grids change their count between instants: move them rigidly
    size_t j=seg[i];
    if(same_[j])w=(n.points[i-from[j]+nfrom[j]].p-p.p)*(4.f*d);
    else if(mat[i]==study::fingers){int h=(p.p-q0[pk::lh]).len2()<(p.p-q0[pk::rh]).len2()?pk::lh:pk::rh;w=(q1[h]-q0[h])*(4.f*d);}
    else w=(n.skull-s.skull)*(4.f*d);
   }
   if(w.len2()>160000.f)w={};
   float r[]={p.p.x,p.p.y,p.p.z,p.n.x,p.n.y,p.n.z,w.x,w.y,w.z,p.u,p.v};memcpy(&v[11*i],r,44);
   auto q=pk::clamp3(p.c);if(mat[i]==study::fingers&&!p.part)q={176,136,118};if(mat[i]==study::metal)q={150,150,150};
   k[4*i]=q.x;k[4*i+1]=q.y;k[4*i+2]=q.z;k[4*i+3]=mat[i];}
  std::vector<unsigned> t;t.reserve(3*s.faces.size());for(auto&x:s.faces){t.push_back(x.a);t.push_back(x.b);t.push_back(x.c);}
  char name[300];snprintf(name,300,"%s/%03d.bin",dir.c_str(),f);FILE*o=fopen(name,"wb");
  unsigned h[]={unsigned(P),unsigned(s.faces.size())};
  fwrite(h,4,2,o);fwrite(v.data(),4,v.size(),o);fwrite(k.data(),1,k.size(),o);fwrite(t.data(),4,t.size(),o);if(fclose(o))return 3;
 }
}
